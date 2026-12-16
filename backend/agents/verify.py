"""Verification: is the original application page still there? One failure never closes a job."""

from dataclasses import dataclass
from datetime import UTC, datetime, timedelta

from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from agents.net import FetchError, safe_fetch
from app.models import Job, JobStatus, JobVerificationLog
from app.services.job_search import safe_external_url

GONE_TO_EXPIRE = 2
ERRORS_TO_REVIEW = 3


@dataclass
class VerifyOutcome:
    outcome: str  # ok | gone | error | blocked
    http_status: int | None = None
    detail: str | None = None


def verify_apply_url(url: str | None, fetch=safe_fetch) -> VerifyOutcome:
    safe = safe_external_url(url)
    if not safe:
        return VerifyOutcome("blocked", detail="unsafe url")
    try:
        result = fetch(safe, accept="text/html,application/xhtml+xml", max_bytes=2_097_152)
    except FetchError as err:
        if err.code in ("blocked_ip", "scheme", "host"):
            return VerifyOutcome("blocked", detail=err.code)
        return VerifyOutcome("error", detail=str(err)[:300])
    except Exception as err:  # one odd URL must never stop publishing or re-verification
        return VerifyOutcome("error", detail=f"unexpected: {type(err).__name__}"[:300])
    if result.status < 400:
        return VerifyOutcome("ok", result.status)
    if result.status in (404, 410):
        return VerifyOutcome("gone", result.status)
    return VerifyOutcome("error", result.status)


def record_verification(db: Session, job: Job, outcome: VerifyOutcome) -> None:
    """Log the check and apply the escalation rules to the job's status."""
    db.add(
        JobVerificationLog(
            job_id=job.id,
            http_status=outcome.http_status,
            outcome=outcome.outcome,
            detail=outcome.detail,
        )
    )
    db.flush()
    now = datetime.now(UTC)
    if outcome.outcome == "ok":
        job.last_verified_at = now
        return
    if outcome.outcome == "blocked":
        job.status, job.review_reason = JobStatus.needs_review, "apply_blocked"
        return
    recent = db.scalars(
        select(JobVerificationLog.outcome)
        .where(JobVerificationLog.job_id == job.id)
        .order_by(JobVerificationLog.checked_at.desc(), JobVerificationLog.id.desc())
        .limit(ERRORS_TO_REVIEW)
    ).all()
    if len(recent) >= GONE_TO_EXPIRE and all(o == "gone" for o in recent[:GONE_TO_EXPIRE]):
        job.status = JobStatus.expired
    elif len(recent) >= ERRORS_TO_REVIEW and all(o in ("error", "gone") for o in recent):
        job.status, job.review_reason = JobStatus.needs_review, "verify_errors"


def reverify_active(db: Session, interval_minutes: int, limit: int = 200, fetch=safe_fetch) -> dict:
    cutoff = datetime.now(UTC) - timedelta(minutes=interval_minutes)
    jobs = (
        db.scalars(
            select(Job)
            .where(
                Job.status.in_([JobStatus.active, JobStatus.verified]),
                or_(Job.last_verified_at.is_(None), Job.last_verified_at <= cutoff),
            )
            .order_by(Job.last_verified_at.asc().nulls_first())
            .limit(limit)
        )
        .unique()
        .all()
    )
    counts = {"checked": 0, "ok": 0, "gone": 0, "error": 0, "blocked": 0}
    for job in jobs:
        outcome = verify_apply_url(job.application_url, fetch=fetch)
        record_verification(db, job, outcome)
        counts["checked"] += 1
        counts[outcome.outcome] += 1
    db.flush()
    return counts
