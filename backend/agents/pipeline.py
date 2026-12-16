"""Discovery pipeline: discover → store raw → extract → validate → dedup → classify → verify →
publish. Deterministic rules decide; AI only fills empty fields. Every record is processed in its
own savepoint, so a crash or a pause never leaves half-written jobs."""

import dataclasses
import hashlib
import json
import logging
import uuid
from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, datetime

from celery.exceptions import SoftTimeLimitExceeded
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from agents.adapters import ADAPTERS, AdapterError
from agents.classify import classify_category, classify_seniority
from agents.dedup import CandidateJob, find_duplicate
from agents.net import FetchError, fetch_json, safe_fetch
from agents.normalize import canonical_url, content_hash, parse_employment, parse_experience
from agents.types import RawJob
from agents.verify import record_verification, verify_apply_url
from ai_engine.services import ai_fill_gaps
from app.core.text import slugify
from app.models import (
    AgentConfiguration,
    AgentLog,
    AgentRun,
    Company,
    Job,
    JobCategory,
    JobDuplicate,
    JobProcessingLog,
    JobSource,
    JobSourceRecord,
    JobStatus,
    RecordStatus,
    VerificationStatus,
)
from app.resume.skills import retag_stale
from app.services.company import unique_company_slug
from app.services.job_search import safe_external_url

log = logging.getLogger(__name__)
MIN_DESCRIPTION = 120
MAX_ATTEMPTS = 3
BATCH = 500


@dataclass
class DiscoverResult:
    seen: int = 0
    new: int = 0
    updated: int = 0
    expired: int = 0
    error: str | None = None


# -- raw records --------------------------------------------------------------------------------


def _serialise(raw: RawJob) -> dict:
    data = dataclasses.asdict(raw)
    data["posted_at"] = raw.posted_at.isoformat() if raw.posted_at else None
    return data


def _deserialise(data: dict) -> RawJob:
    data = dict(data)
    data["posted_at"] = datetime.fromisoformat(data["posted_at"]) if data.get("posted_at") else None
    return RawJob(**{k: v for k, v in data.items() if k in RawJob.__dataclass_fields__})


def _hash(data: dict) -> str:
    return hashlib.sha256(json.dumps(data, sort_keys=True, default=str).encode()).hexdigest()


def _agent_log(db: Session, run: AgentRun | None, level: str, message: str, **context) -> None:
    db.add(AgentLog(run_id=run.id if run else None, level=level, message=message, context=context))


_OPEN_RECORD = (RecordStatus.ready, RecordStatus.published)
_OPEN_JOB = (
    JobStatus.active,
    JobStatus.verified,
    JobStatus.pending_verification,
    JobStatus.needs_review,
)


def discover_source(
    db: Session, source: JobSource, run: AgentRun | None = None, fetch=fetch_json
) -> DiscoverResult:
    result = DiscoverResult()
    now = datetime.now(UTC)
    source.last_checked_at = now
    try:
        jobs = ADAPTERS[source.kind].fetch(source, fetch=fetch)
    except (FetchError, AdapterError) as err:
        source.last_status = "error"
        source.last_error = str(err)[:500]
        source.consecutive_failures += 1
        result.error = str(err)
        _agent_log(
            db,
            run,
            "error",
            "source failed",
            source=f"{source.kind}:{source.identifier}",
            error=str(err)[:300],
        )
        db.flush()
        return result

    records = {
        r.external_id: r
        for r in db.scalars(select(JobSourceRecord).where(JobSourceRecord.source_id == source.id))
    }
    if not jobs and any(r.status in _OPEN_RECORD for r in records.values()):
        # A board with open jobs does not usually empty in one go; trust it on the next check.
        source.last_status = "error"
        source.last_error = "feed returned no jobs; open jobs kept until it does again"
        source.consecutive_failures += 1
        result.error = source.last_error
        _agent_log(db, run, "warning", "empty feed", source=f"{source.kind}:{source.identifier}")
        db.flush()
        return result
    seen_ids = set()
    for job in jobs:
        data = _serialise(job)
        digest = _hash(data)
        seen_ids.add(job.external_id)
        result.seen += 1
        record = records.get(job.external_id)
        if record is None:
            db.add(
                JobSourceRecord(
                    source_id=source.id,
                    external_id=job.external_id,
                    raw=data,
                    raw_hash=digest,
                    status=RecordStatus.new,
                )
            )
            result.new += 1
            continue
        record.last_seen_at = now
        if record.raw_hash != digest:
            record.raw, record.raw_hash = data, digest
            result.updated += 1
            if record.status in (RecordStatus.rejected, RecordStatus.failed):
                # Retried from scratch: a job rejected at publish (link gone) stays rejected,
                # and the record makes a new one.
                record.status, record.attempts, record.error = RecordStatus.new, 0, None
                record.reject_reason, record.job_id = None, None

    for external_id, record in records.items():
        if external_id in seen_ids:
            continue
        if record.status in (RecordStatus.new, RecordStatus.extracted, RecordStatus.failed):
            record.status = RecordStatus.expired  # never became a job
            continue
        if record.status not in _OPEN_RECORD or not record.job_id:
            continue
        job = db.get(Job, record.job_id)  # ready/published records own their job
        if job and job.status in _OPEN_JOB:
            job.status = JobStatus.expired
            job.review_reason = None
            record.status = RecordStatus.expired
            result.expired += 1

    source.last_status = "ok"
    source.last_error = None
    source.consecutive_failures = 0
    source.jobs_seen_last = result.seen
    db.flush()
    return result


# -- processing ---------------------------------------------------------------------------------


def _ensure_company(db: Session, raw: RawJob, source: JobSource) -> Company:
    name = raw.company_name.strip() or source.company_name
    # Only rows discovery made, or an employer company an admin has verified. A self-registered
    # employer can name a company anything, so an unverified one never receives these jobs.
    company = db.scalar(
        select(Company)
        .where(
            func.lower(Company.name) == name.lower(),
            or_(
                Company.created_by.is_(None),
                Company.verification_status == VerificationStatus.verified,
            ),
        )
        .order_by(Company.created_by.is_(None).desc(), Company.created_at, Company.id)
        .limit(1)
    )
    if company is None:
        company = Company(
            name=name,
            slug=unique_company_slug(db, name),
            website=source.company_website,
            verification_status=VerificationStatus.unverified,
        )
        db.add(company)
        db.flush()
    return company


def _reject(record: JobSourceRecord, reason: str) -> str:
    record.status = RecordStatus.rejected
    record.reject_reason = reason
    return "rejected"


def _job_slug(raw: RawJob, company: Company) -> str:
    suffix = hashlib.sha256(f"{company.id}:{raw.external_id}".encode()).hexdigest()[:6]
    return f"{slugify(raw.title, 80)}-{company.slug[:60]}-{suffix}"


def process_record(
    db: Session, record: JobSourceRecord, source: JobSource, provider, run: AgentRun | None = None
) -> str:
    if record.job_id:
        return str(record.status)
    raw = _deserialise(record.raw)
    if not raw.title.strip():
        return _reject(record, "missing_title")
    if not raw.apply_url:
        return _reject(record, "missing_apply_url")
    if not safe_external_url(raw.apply_url):
        return _reject(record, "unsafe_apply_url")
    if len(raw.description_text.strip()) < MIN_DESCRIPTION:
        return _reject(record, "short_description")

    company = _ensure_company(db, raw, source)
    candidate = CandidateJob(
        title=raw.title,
        location_text=raw.location_text,
        country=raw.country,
        description_text=raw.description_text,
        apply_url=raw.apply_url,
        source_url=raw.source_url,
    )
    duplicate = find_duplicate(db, candidate, company, provider)
    if duplicate and not duplicate.needs_review:
        db.add(
            JobDuplicate(
                job_id=duplicate.job_id,
                record_id=record.id,
                layer=duplicate.layer,
                score=duplicate.score,
            )
        )
        record.status, record.job_id = RecordStatus.duplicate, duplicate.job_id
        return "duplicate"

    experience = parse_experience(raw.description_text)
    facts = {
        "category": classify_category(raw.title, raw.department, raw.description_text),
        "experience_min": experience[0] if experience else None,
        "experience_max": experience[1] if experience else None,
        "employment_type": raw.employment_type or parse_employment(raw.title),
        "workplace_type": raw.workplace_type,
    }
    facts["seniority"] = classify_seniority(raw.title, facts["experience_min"])
    missing = {k for k, v in facts.items() if v is None and k != "experience_max"}
    facts.update(ai_fill_gaps(provider, raw, missing))

    canonical = canonical_url(raw.apply_url)
    if db.scalar(select(Job.id).where(Job.canonical_url == canonical)):
        canonical = None  # the URL belongs to another company's job; keep ours without it
    category_id = None
    if facts.get("category"):
        category_id = db.scalar(select(JobCategory.id).where(JobCategory.slug == facts["category"]))
    slug = _job_slug(raw, company)
    if db.scalar(select(Job.id).where(Job.slug == slug)):
        slug = f"{slug}-{uuid.uuid4().hex[:4]}"  # this record's earlier job was rejected
    job = Job(
        slug=slug,
        title=raw.title[:250],
        company_id=company.id,
        description=raw.description_text,
        description_lang=(raw.raw_language or None),
        location_text=raw.location_text,
        country=raw.country,
        workplace_type=facts.get("workplace_type"),
        employment_type=facts.get("employment_type"),
        experience_min=facts.get("experience_min"),
        experience_max=facts.get("experience_max"),
        seniority=facts.get("seniority"),
        salary_min=raw.salary_min,
        salary_max=raw.salary_max,
        salary_currency=raw.salary_currency,
        salary_period=raw.salary_period,
        application_url=raw.apply_url,
        source_url=raw.source_url,
        canonical_url=canonical,
        content_hash=content_hash(company.name, raw.title, raw.location_text, raw.description_text),
        status=JobStatus.needs_review if duplicate else JobStatus.pending_verification,
        review_reason="duplicate" if duplicate else None,
        category_id=category_id,
        posted_at=raw.posted_at,
        source_id=source.id,
        external_id=raw.external_id,
    )
    db.add(job)
    db.flush()
    record.job_id = job.id
    record.status = RecordStatus.ready
    if duplicate:
        db.add(
            JobProcessingLog(
                record_id=record.id,
                job_id=job.id,
                run_id=run.id if run else None,
                step="dedup",
                status="skip",
                message=f"possible duplicate of {duplicate.job_id} ({duplicate.score:.2f})",
            )
        )
    return "needs_review" if duplicate else "ready"


def publish_ready(
    db: Session, target: int, verify_fetch=safe_fetch, now: datetime | None = None
) -> int:
    now = now or datetime.now(UTC)
    day_start = now.replace(hour=0, minute=0, second=0, microsecond=0)
    published_today = (
        db.scalar(select(func.count()).select_from(Job).where(Job.published_at >= day_start)) or 0
    )
    remaining = max(0, target - published_today)
    if remaining == 0:
        return 0
    rows = (
        db.execute(
            select(JobSourceRecord, Job)
            .join(Job, Job.id == JobSourceRecord.job_id)
            .where(
                JobSourceRecord.status == RecordStatus.ready,
                Job.status == JobStatus.pending_verification,
            )
            .order_by(Job.posted_at.desc().nulls_last())
            .limit(remaining * 3)
        )
        .unique()
        .all()
    )
    published = 0
    for record, job in rows:
        if published >= remaining:
            break
        outcome = verify_apply_url(job.application_url, fetch=verify_fetch)
        record_verification(db, job, outcome)
        if outcome.outcome == "ok":
            job.status, job.published_at, job.last_verified_at = JobStatus.active, now, now
            record.status = RecordStatus.published
            published += 1
        elif outcome.outcome == "gone":
            job.status = JobStatus.rejected
            _reject(record, "apply_url_gone")
        elif outcome.outcome == "blocked":
            job.status, job.review_reason = JobStatus.needs_review, "apply_blocked"
        db.flush()
    return published


# -- runs ---------------------------------------------------------------------------------------


def _config(db: Session) -> AgentConfiguration:
    return db.get(AgentConfiguration, 1)


def run_discovery(
    db: Session,
    trigger: str,
    source_id=None,
    force: bool = False,
    should_continue: Callable[[], bool] = lambda: True,
    fetch=fetch_json,
    verify_fetch=safe_fetch,
    provider=None,
) -> AgentRun:
    from ai_engine import DisabledProvider

    provider = provider or DisabledProvider()
    run = AgentRun(trigger=trigger, source_id=source_id, status="running", counts={})
    db.add(run)
    db.commit()
    counts = {
        "sources_checked": 0,
        "sources_failed": 0,
        "discovered": 0,
        "new": 0,
        "updated": 0,
        "expired": 0,
        "processed": 0,
        "rejected": 0,
        "duplicates": 0,
        "needs_review": 0,
        "failed": 0,
        "published": 0,
    }
    cancelled = False
    try:
        query = select(JobSource).order_by(JobSource.priority, JobSource.company_name)
        if source_id:
            query = query.where(JobSource.id == source_id)
            if not force:
                query = query.where(JobSource.enabled.is_(True))
        else:
            query = query.where(JobSource.enabled.is_(True))
        sources = db.scalars(query).all()

        for source in sources:
            if not should_continue():
                cancelled = True
                break
            result = discover_source(db, source, run, fetch=fetch)
            counts["sources_checked"] += 1
            counts["sources_failed"] += 1 if result.error else 0
            counts["discovered"] += result.seen
            counts["new"] += result.new
            counts["updated"] += result.updated
            counts["expired"] += result.expired
            db.commit()

        source_ids = [s.id for s in sources]
        if not cancelled and source_ids:
            by_id = {s.id: s for s in sources}
            pending = db.scalars(
                select(JobSourceRecord)
                .where(
                    JobSourceRecord.status == RecordStatus.new,
                    JobSourceRecord.source_id.in_(source_ids),
                )
                .order_by(JobSourceRecord.fetched_at)
                .limit(BATCH)
            ).all()
            for record in pending:
                if not should_continue():
                    cancelled = True
                    break
                outcome = _process_safely(db, record, by_id[record.source_id], provider, run)
                counts["processed"] += 1
                key = {
                    "rejected": "rejected",
                    "duplicate": "duplicates",
                    "needs_review": "needs_review",
                    "failed": "failed",
                }.get(outcome)
                if key:
                    counts[key] += 1
                db.commit()

        if not cancelled:
            retag_stale(db)  # after the batch, so company boilerplate can be recognised
            db.commit()
            counts["published"] = publish_ready(
                db, _config(db).daily_target, verify_fetch=verify_fetch
            )
            db.commit()
        run.status = "cancelled" if cancelled else "completed"
    except Exception as err:  # unexpected bug: record it, never leave the run "running"
        db.rollback()
        log.exception("discovery run failed")
        run = db.merge(run)
        run.status, run.error = "failed", str(err)[:1000]
    run.counts = counts
    run.finished_at = datetime.now(UTC)
    _agent_log(db, run, "info", f"run {run.status}", **counts)
    db.commit()
    return run


def _process_safely(
    db: Session, record: JobSourceRecord, source: JobSource, provider, run: AgentRun
) -> str:
    savepoint = db.begin_nested()
    try:
        outcome = process_record(db, record, source, provider, run)
        savepoint.commit()
        return outcome
    except SoftTimeLimitExceeded:
        savepoint.rollback()  # the run is out of time; not this record's fault
        raise
    except Exception as err:
        savepoint.rollback()
        record.attempts += 1
        record.error = f"{type(err).__name__}: {err}"[:1000]
        if record.attempts >= MAX_ATTEMPTS:
            record.status = RecordStatus.failed
        db.add(
            JobProcessingLog(
                record_id=record.id,
                run_id=run.id,
                step="process",
                status="error",
                message=record.error,
            )
        )
        return "failed" if record.status == RecordStatus.failed else "retry"


__all__ = ["DiscoverResult", "discover_source", "process_record", "publish_ready", "run_discovery"]
