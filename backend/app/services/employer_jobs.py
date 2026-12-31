"""Jobs posted by employers. Every save runs the same checks as a discovered job, then the
company's verification status decides where the job goes:

- verified company, checks pass → active
- unverified or pending company, checks pass → needs_review ("employer_unverified")
- a check fails → draft with the reason, for the employer to fix and save again
- rejected company → refused
"""

import uuid
from datetime import UTC, datetime, timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session

from agents.classify import classify_category, classify_seniority
from agents.dedup import CandidateJob, find_duplicate
from agents.net import safe_fetch
from agents.normalize import canonical_url, content_hash
from agents.verify import verify_apply_url
from app.core.text import slugify
from app.models import Company, Job, JobCategory, JobStatus, User, VerificationStatus
from app.resume.skills import tag_job
from app.schemas.employer_jobs import EmployerJobOut, JobIn

LIVE = (JobStatus.active, JobStatus.verified)
UNVERIFIED = "employer_unverified"


class EmployerJobError(Exception):
    def __init__(self, status: int, code: str, message: str):
        super().__init__(message)
        self.status, self.code, self.message = status, code, message


def get_apply_fetch():
    """The fetcher used to check apply links (a dependency, so tests can swap it)."""
    return safe_fetch


def _category_id(db: Session, data: JobIn) -> uuid.UUID | None:
    slug = data.category or classify_category(data.title, None, data.description)
    if not slug:
        return None
    found = db.scalar(select(JobCategory.id).where(JobCategory.slug == slug))
    if found is None and data.category:
        raise EmployerJobError(422, "unknown_category", "Choose a category from the list.")
    return found


def _new_slug(db: Session, title: str, company: Company) -> str:
    base = f"{slugify(title, 80)}-{company.slug[:60]}"
    while True:
        slug = f"{base}-{uuid.uuid4().hex[:6]}"
        if db.scalar(select(Job.id).where(Job.slug == slug)) is None:
            return slug


def run_checks(db: Session, job: Job, company: Company, fetch=safe_fetch) -> None:
    """Decide the job's status from the checks and the company. Assumes the fields are set."""
    now = datetime.now(UTC)
    canonical = canonical_url(job.application_url)
    candidate = CandidateJob(
        title=job.title,
        location_text=job.location_text,
        country=job.country,
        description_text=job.description or "",
        apply_url=job.application_url,
        source_url=None,
    )
    duplicate = find_duplicate(db, candidate, company, exclude_job_id=job.id)
    elsewhere = db.scalar(
        select(Job.id).where(Job.canonical_url == canonical, Job.id != job.id).limit(1)
    )
    # The URL is unique across jobs; a job whose link is listed elsewhere keeps none.
    job.canonical_url = None if elsewhere else canonical
    job.content_hash = content_hash(
        company.name, job.title, job.location_text, job.description or ""
    )
    if (duplicate and not duplicate.needs_review) or elsewhere:
        job.status, job.review_reason = JobStatus.draft, "duplicate"
        return
    outcome = verify_apply_url(job.application_url, fetch=fetch)
    if outcome.outcome == "blocked":
        job.status, job.review_reason = JobStatus.draft, "unsafe_apply_url"
        return
    if outcome.outcome != "ok":
        job.status, job.review_reason = JobStatus.draft, "apply_url_unreachable"
        return
    job.last_verified_at = now
    if company.verification_status == VerificationStatus.verified:
        job.status, job.review_reason = JobStatus.active, None
        if job.published_at is None:
            job.published_at = now
            job.posted_at = now
    else:
        job.status, job.review_reason = JobStatus.needs_review, UNVERIFIED


def submit_job(
    db: Session, user: User, company: Company, data: JobIn, job: Job | None = None, fetch=safe_fetch
) -> Job:
    if company.verification_status == VerificationStatus.rejected:
        raise EmployerJobError(
            403, "company_rejected", "Your company was not approved, so it cannot post jobs."
        )
    if job is not None and job.status == JobStatus.rejected:
        raise EmployerJobError(
            409, "job_rejected", "This job was rejected by a moderator and cannot be edited."
        )
    fields = data.model_dump(exclude={"category", "expires_in_days"})
    category_id = _category_id(db, data)
    if job is None:
        job = Job(
            slug=_new_slug(db, data.title, company),
            company_id=company.id,
            origin="employer",
            created_by=user.id,
            status=JobStatus.draft,
        )
        db.add(job)
    for key, value in fields.items():
        setattr(job, key, value)
    job.category_id = category_id
    job.seniority = classify_seniority(data.title, data.experience_min)
    job.expires_at = datetime.now(UTC) + timedelta(days=data.expires_in_days)
    db.flush()
    run_checks(db, job, company, fetch)
    db.flush()
    tag_job(db, job)
    return job


def company_jobs(db: Session, company_id: uuid.UUID):
    """The company's own (employer-posted) jobs. Discovered jobs and deleted jobs are not here."""
    return select(Job).where(
        Job.company_id == company_id, Job.origin == "employer", Job.status != JobStatus.deleted
    )


def get_company_job(db: Session, company_id: uuid.UUID, job_id: uuid.UUID) -> Job | None:
    return db.scalar(company_jobs(db, company_id).where(Job.id == job_id))


def close_job(job: Job) -> Job:
    if job.status == JobStatus.rejected:
        # Closing, then editing, would re-run the checks and undo a moderator's decision.
        raise EmployerJobError(
            409, "job_rejected", "This job was rejected by a moderator and cannot be changed."
        )
    job.status, job.review_reason = JobStatus.closed, None
    return job


def set_company_status(
    db: Session, company: Company, status: VerificationStatus, fetch=safe_fetch
) -> None:
    """Change a company's verification and move its employer jobs with it. Leaving `verified`
    sends live jobs back to review; becoming verified republishes those that still pass."""
    previous = company.verification_status
    company.verification_status = status
    db.flush()
    employer_jobs = select(Job).where(Job.company_id == company.id, Job.origin == "employer")
    if previous == VerificationStatus.verified and status != VerificationStatus.verified:
        for job in db.scalars(employer_jobs.where(Job.status.in_(LIVE))).unique():
            job.status, job.review_reason = JobStatus.needs_review, UNVERIFIED
    elif status == VerificationStatus.verified and previous != VerificationStatus.verified:
        waiting = employer_jobs.where(
            Job.status == JobStatus.needs_review, Job.review_reason == UNVERIFIED
        )
        for job in db.scalars(waiting).unique():
            run_checks(db, job, company, fetch)
    db.flush()


def expire_overdue(db: Session, now: datetime | None = None) -> int:
    now = now or datetime.now(UTC)
    rows = db.scalars(
        select(Job).where(Job.origin == "employer", Job.status.in_(LIVE), Job.expires_at < now)
    ).unique()
    count = 0
    for job in rows:
        job.status = JobStatus.expired
        count += 1
    return count


def job_out(job: Job) -> EmployerJobOut:
    return EmployerJobOut(
        id=job.id,
        slug=job.slug,
        title=job.title,
        status=str(job.status),
        review_reason=job.review_reason,
        description=job.description,
        location_text=job.location_text,
        country=job.country,
        city=job.city,
        workplace_type=str(job.workplace_type) if job.workplace_type else None,
        employment_type=str(job.employment_type) if job.employment_type else None,
        experience_min=job.experience_min,
        experience_max=job.experience_max,
        salary_min=job.salary_min,
        salary_max=job.salary_max,
        salary_currency=job.salary_currency,
        salary_period=str(job.salary_period) if job.salary_period else None,
        application_url=job.application_url,
        category=job.category.slug if job.category else None,
        skills=sorted(s.skill.slug for s in job.skills),
        created_at=job.created_at,
        published_at=job.published_at,
        expires_at=job.expires_at,
    )
