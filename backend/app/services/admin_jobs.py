"""Admin console: the overview figures and job moderation. Deletion is soft (status `deleted`,
hidden everywhere) and restore puts back the status the job had before."""

import uuid
from datetime import UTC, date, datetime, timedelta

from sqlalchemy import Date, cast, func, or_, select
from sqlalchemy.orm import Session

from agents.normalize import canonical_url
from agents.report import daily_report
from agents.verify import record_verification, verify_apply_url
from app.models import (
    Company,
    EmailNotification,
    Job,
    JobCategory,
    JobDuplicate,
    JobPageView,
    JobProcessingLog,
    JobSourceRecord,
    JobStatus,
    JobVerificationLog,
    OutboundClick,
    Role,
    User,
    UserRole,
    UserStatus,
    VerificationStatus,
)
from app.resume.skills import tag_job

APPROVABLE = (JobStatus.needs_review, JobStatus.draft, JobStatus.pending_verification)
EXPIRABLE = (JobStatus.active, JobStatus.verified)


class AdminJobError(Exception):
    def __init__(self, status: int, code: str, message: str):
        super().__init__(message)
        self.status, self.code, self.message = status, code, message


def _counts(db: Session, column, *where) -> dict[str, int]:
    return {
        str(k): v
        for k, v in db.execute(select(column, func.count()).where(*where).group_by(column)).all()
    }


def overview(db: Session) -> dict:
    now = datetime.now(UTC)
    today = now.date()
    start = today - timedelta(days=29)
    start_at = datetime.combine(start, datetime.min.time(), tzinfo=UTC)
    week_ago = now - timedelta(days=7)

    by_role = {r.value: 0 for r in Role} | _counts(db, UserRole.role)
    by_status = {s.value: 0 for s in UserStatus} | _counts(db, User.status)
    companies = {s.value: 0 for s in VerificationStatus} | _counts(db, Company.verification_status)
    jobs = {s.value: 0 for s in JobStatus} | _counts(db, Job.status)

    views = dict(
        db.execute(
            select(JobPageView.day, func.sum(JobPageView.views))
            .where(JobPageView.day >= start)
            .group_by(JobPageView.day)
        ).all()
    )
    click_day = cast(func.timezone("UTC", OutboundClick.created_at), Date)
    clicks = dict(
        db.execute(
            select(click_day, func.count())
            .where(OutboundClick.created_at >= start_at)
            .group_by(click_day)
        ).all()
    )
    series = []
    for i in range(30):
        day: date = start + timedelta(days=i)
        series.append(
            {
                "day": day.isoformat(),
                "views": int(views.get(day, 0)),
                "apply_clicks": clicks.get(day, 0),
            }
        )
    email = {"sent": 0, "failed": 0, "suppressed": 0} | {
        k: v
        for k, v in _counts(
            db, EmailNotification.status, EmailNotification.created_at >= week_ago
        ).items()
        if k in ("sent", "failed", "suppressed")
    }
    report = daily_report(db, today)
    return {
        "users": {"by_role": by_role, "by_status": by_status},
        "companies": companies,
        "jobs": {
            "by_status": jobs,
            "pending_review": jobs.get("needs_review", 0),
            "duplicates": db.scalar(select(func.count()).select_from(JobDuplicate)) or 0,
        },
        # Our own beacon counter, not third-party analytics.
        "job_page_views_30d": sum(s["views"] for s in series),
        "apply_clicks_30d": sum(s["apply_clicks"] for s in series),
        "email_7d": email,
        "discovery_today": {
            "runs": report.runs,
            "discovered": report.discovered,
            "published": report.published,
            "duplicates": report.duplicates,
            "rejected": report.rejected,
        },
        "series": series,
    }


def search(
    db: Session,
    *,
    q: str | None,
    status: JobStatus | None,
    origin: str | None,
    company: str | None,
    source_id: uuid.UUID | None,
    date_from: date | None,
    date_to: date | None,
    page: int,
    page_size: int,
) -> tuple[list[Job], int]:
    stmt = select(Job).join(Company, Company.id == Job.company_id)
    if q:
        like = f"%{q.replace('%', r'\%').replace('_', r'\_')}%"
        stmt = stmt.where(or_(Job.title.ilike(like), Company.name.ilike(like), Job.slug == q))
    if status:
        stmt = stmt.where(Job.status == status)
    if origin:
        stmt = stmt.where(Job.origin == origin)
    if company:
        stmt = stmt.where(Company.slug == company)
    if source_id:
        stmt = stmt.where(Job.source_id == source_id)
    if date_from:
        stmt = stmt.where(
            Job.first_discovered_at >= datetime.combine(date_from, datetime.min.time(), tzinfo=UTC)
        )
    if date_to:
        end = datetime.combine(date_to + timedelta(days=1), datetime.min.time(), tzinfo=UTC)
        stmt = stmt.where(Job.first_discovered_at < end)
    total = db.scalar(select(func.count()).select_from(stmt.subquery())) or 0
    rows = (
        db.scalars(
            stmt.order_by(Job.first_discovered_at.desc(), Job.id)
            .offset((page - 1) * page_size)
            .limit(page_size)
        )
        .unique()
        .all()
    )
    return rows, total


def job_or_404(db: Session, job_id: uuid.UUID) -> Job:
    job = db.get(Job, job_id)
    if job is None:
        raise AdminJobError(404, "not_found", "Job not found.")
    return job


def detail(db: Session, job: Job) -> dict:
    record = db.scalar(
        select(JobSourceRecord)
        .where(JobSourceRecord.job_id == job.id)
        .order_by(JobSourceRecord.fetched_at.desc())
        .limit(1)
    )
    logs = db.scalars(
        select(JobProcessingLog)
        .where(JobProcessingLog.job_id == job.id)
        .order_by(JobProcessingLog.created_at.desc())
        .limit(50)
    ).all()
    checks = db.scalars(
        select(JobVerificationLog)
        .where(JobVerificationLog.job_id == job.id)
        .order_by(JobVerificationLog.checked_at.desc())
        .limit(20)
    ).all()
    dups = db.scalars(
        select(JobDuplicate)
        .where(JobDuplicate.job_id == job.id)
        .order_by(JobDuplicate.created_at.desc())
    ).all()
    return {
        "job": job_full(job),
        "source_record": None
        if record is None
        else {
            "id": str(record.id),
            "external_id": record.external_id,
            "status": str(record.status),
            "reject_reason": record.reject_reason,
            "fetched_at": record.fetched_at,
            "last_seen_at": record.last_seen_at,
        },
        "processing_logs": [
            {"step": x.step, "status": x.status, "message": x.message, "created_at": x.created_at}
            for x in logs
        ],
        "verification_logs": [
            {
                "outcome": x.outcome,
                "http_status": x.http_status,
                "detail": x.detail,
                "checked_at": x.checked_at,
            }
            for x in checks
        ],
        "duplicates": [
            {
                "record_id": str(x.record_id),
                "layer": x.layer,
                "score": x.score,
                "created_at": x.created_at,
            }
            for x in dups
        ],
    }


def job_row(job: Job) -> dict:
    return {
        "id": str(job.id),
        "slug": job.slug,
        "title": job.title,
        "company": {"name": job.company.name, "slug": job.company.slug},
        "status": str(job.status),
        "review_reason": job.review_reason,
        "origin": job.origin,
        "source_id": str(job.source_id) if job.source_id else None,
        "first_discovered_at": job.first_discovered_at,
        "published_at": job.published_at,
    }


def job_full(job: Job) -> dict:
    return job_row(job) | {
        "description": job.description,
        "location_text": job.location_text,
        "country": job.country,
        "city": job.city,
        "workplace_type": str(job.workplace_type) if job.workplace_type else None,
        "employment_type": str(job.employment_type) if job.employment_type else None,
        "experience_min": job.experience_min,
        "experience_max": job.experience_max,
        "salary_min": job.salary_min,
        "salary_max": job.salary_max,
        "salary_currency": job.salary_currency,
        "salary_period": str(job.salary_period) if job.salary_period else None,
        "application_url": job.application_url,
        "source_url": job.source_url,
        "category": job.category.slug if job.category else None,
        "skills": sorted(s.skill.slug for s in job.skills),
        "expires_at": job.expires_at,
        "last_verified_at": job.last_verified_at,
        "status_before_delete": job.status_before_delete,
    }


def update(db: Session, job: Job, changes: dict) -> Job:
    """Apply validated field changes. A new apply link must not be listed by another job.
    Everything is checked before the job is touched."""
    _check_ranges({k: changes.get(k, getattr(job, k)) for k in _RANGE_FIELDS})
    category_id = job.category_id
    if "category" in changes:
        slug = changes.pop("category")
        category_id = None
        if slug:
            category_id = db.scalar(select(JobCategory.id).where(JobCategory.slug == slug))
            if category_id is None:
                raise AdminJobError(422, "unknown_category", "Choose a category from the list.")
    canonical = job.canonical_url
    if "application_url" in changes:
        canonical = canonical_url(changes["application_url"])
        taken = db.scalar(
            select(Job.id).where(Job.canonical_url == canonical, Job.id != job.id).limit(1)
        )
        if taken:
            raise AdminJobError(409, "duplicate_url", "Another job already uses this apply link.")
    job.category_id, job.canonical_url = category_id, canonical
    for key, value in changes.items():
        setattr(job, key, value)
    db.flush()
    tag_job(db, job)
    return job


_PAIRS = (("experience_min", "experience_max"), ("salary_min", "salary_max"))
_RANGE_FIELDS = tuple(f for pair in _PAIRS for f in pair)


def _check_ranges(values: dict) -> None:
    for low, high in _PAIRS:
        a, b = values[low], values[high]
        if a is not None and b is not None and a > b:
            raise AdminJobError(422, "invalid_range", f"{low} is more than {high}.")


def approve(job: Job) -> Job:
    if job.status not in APPROVABLE:
        raise AdminJobError(409, "invalid_transition", f"A {job.status} job cannot be approved.")
    now = datetime.now(UTC)
    job.status, job.review_reason = JobStatus.active, None
    if job.published_at is None:
        job.published_at = now
    return job


def reject(job: Job) -> Job:
    if job.status in (JobStatus.rejected, JobStatus.deleted):
        raise AdminJobError(409, "invalid_transition", f"A {job.status} job cannot be rejected.")
    job.status, job.review_reason = JobStatus.rejected, "admin_rejected"
    return job


def expire(job: Job) -> Job:
    if job.status not in EXPIRABLE:
        raise AdminJobError(409, "invalid_transition", "Only an open job can be expired.")
    job.status = JobStatus.expired
    return job


def reverify(db: Session, job: Job, fetch) -> str:
    if job.status == JobStatus.deleted:
        raise AdminJobError(409, "invalid_transition", "Restore the job before checking it.")
    outcome = verify_apply_url(job.application_url, fetch=fetch)
    record_verification(db, job, outcome)
    return outcome.outcome


def delete(job: Job) -> Job:
    if job.status == JobStatus.deleted:
        raise AdminJobError(409, "invalid_transition", "This job is already deleted.")
    job.status_before_delete = str(job.status)
    job.status = JobStatus.deleted
    return job


def restore(job: Job) -> Job:
    if job.status != JobStatus.deleted:
        raise AdminJobError(409, "invalid_transition", "Only a deleted job can be restored.")
    job.status = JobStatus(job.status_before_delete or JobStatus.needs_review)
    job.status_before_delete = None
    return job
