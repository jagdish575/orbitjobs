"""Celery tasks. Each is a thin wrapper around agents.* functions."""

import time
from datetime import UTC, datetime, timedelta

from sqlalchemy import select, update
from sqlalchemy.exc import OperationalError

from agents.dedup import CandidateJob, find_duplicate
from agents.pipeline import publish_ready, run_discovery
from agents.verify import reverify_active
from ai_engine import get_provider
from app.models import (
    AgentConfiguration,
    AgentRun,
    Job,
    JobDuplicate,
    JobSourceRecord,
    JobStatus,
    RecordStatus,
)
from workers import runtime
from workers.celery_app import celery_app


def _config(db) -> AgentConfiguration:
    return db.get(AgentConfiguration, 1)


@celery_app.task
def discovery_tick() -> str:
    with runtime.get_session() as db:
        config = _config(db)
        if str(config.state) != "running":
            return f"skipped:{config.state}"
        last = db.scalar(
            select(AgentRun.finished_at)
            .where(AgentRun.status == "completed", AgentRun.trigger == "schedule")
            .order_by(AgentRun.finished_at.desc())
            .limit(1)
        )
        if last and datetime.now(UTC) - last < timedelta(minutes=config.discovery_interval_minutes):
            return "skipped:not_due"
    run_discovery_task.delay("schedule")
    return "started"


@celery_app.task(autoretry_for=(OperationalError,), retry_backoff=30, max_retries=3)
def run_discovery_task(trigger: str, source_id: str | None = None, force: bool = False) -> str:
    with runtime.discovery_lock() as acquired:
        if not acquired:
            return "locked"
        with runtime.get_session() as db:
            # Holding the lock means no other run is alive: anything still "running" was cut
            # off by a crash or the hard time limit.
            db.execute(
                update(AgentRun)
                .where(AgentRun.status == "running")
                .values(
                    status="failed",
                    finished_at=datetime.now(UTC),
                    error="interrupted (worker stopped or hit its time limit)",
                )
            )
            db.commit()
            redis_client = runtime.get_redis_client()
            budget = _config(db).ai_daily_token_budget
            provider = get_provider(redis_client, budget=lambda: budget)
            run = run_discovery(
                db,
                trigger,
                source_id=source_id,
                force=force,
                should_continue=lambda: runtime.should_continue(),
                fetch=runtime.fetch,
                verify_fetch=runtime.verify_fetch,
                provider=provider,
            )
            redis_client.delete(runtime.CANCEL_KEY)
            return str(run.id)


@celery_app.task
def publish_task() -> int:
    with runtime.get_session() as db:
        if str(_config(db).state) != "running":
            return 0
        count = publish_ready(db, _config(db).daily_target, verify_fetch=runtime.verify_fetch)
        db.commit()
        return count


@celery_app.task
def verify_task() -> dict:
    with runtime.get_session() as db:
        counts = reverify_active(
            db, _config(db).verify_interval_minutes, fetch=runtime.verify_fetch
        )
        db.commit()
        return counts


@celery_app.task
def retry_failed_task() -> int:
    with runtime.get_session() as db:
        result = db.execute(
            update(JobSourceRecord)
            .where(JobSourceRecord.status == RecordStatus.failed)
            .values(status=RecordStatus.new, attempts=0, error=None)
        )
        db.commit()
        return result.rowcount or 0


@celery_app.task
def reprocess_task(record_ids: list[str] | None = None, status: str | None = None) -> int:
    with runtime.get_session() as db:
        query = update(JobSourceRecord).where(JobSourceRecord.job_id.is_(None))
        if record_ids:
            query = query.where(JobSourceRecord.id.in_(record_ids))
        else:
            query = query.where(JobSourceRecord.status == (status or RecordStatus.rejected))
        result = db.execute(
            query.values(status=RecordStatus.new, attempts=0, error=None, reject_reason=None)
        )
        db.commit()
        return result.rowcount or 0


@celery_app.task
def heartbeat() -> None:
    runtime.get_redis_client().set(runtime.HEARTBEAT_KEY, int(time.time()), ex=300)


@celery_app.task
def dedup_review_task(limit: int = 500) -> dict:
    """Re-check jobs flagged as possible duplicates against everything else now in the database."""
    counts = {"duplicates": 0, "cleared": 0, "still_review": 0}
    with runtime.get_session() as db:
        jobs = (
            db.scalars(
                select(Job)
                .where(Job.status == JobStatus.needs_review, Job.review_reason == "duplicate")
                .limit(limit)
            )
            .unique()
            .all()
        )
        for job in jobs:
            candidate = CandidateJob(
                title=job.title,
                location_text=job.location_text,
                country=job.country,
                description_text=job.description or "",
                apply_url=job.application_url,
                source_url=job.source_url,
            )
            match = find_duplicate(db, candidate, job.company, exclude_job_id=job.id)
            if match and not match.needs_review:
                job.status, job.review_reason = JobStatus.rejected, None
                for record in db.scalars(
                    select(JobSourceRecord).where(JobSourceRecord.job_id == job.id)
                ):
                    db.add(
                        JobDuplicate(
                            job_id=match.job_id,
                            record_id=record.id,
                            layer=match.layer,
                            score=match.score,
                        )
                    )
                    record.status, record.job_id = RecordStatus.duplicate, match.job_id
                counts["duplicates"] += 1
            elif match:
                counts["still_review"] += 1
            else:
                job.review_reason = None
                job.status = (
                    JobStatus.active if job.published_at else JobStatus.pending_verification
                )
                counts["cleared"] += 1
        db.commit()
    return counts


@celery_app.task
def expire_employer_jobs_task() -> int:
    """Employer jobs end on their expiry date (7-90 days after posting)."""
    from app.services.employer_jobs import expire_overdue

    with runtime.get_session() as db:
        count = expire_overdue(db)
        db.commit()
        return count


@celery_app.task
def tag_job_skills_task(limit: int = 2000) -> int:
    """Re-tag jobs whose skills came from an older version of the curated list."""
    from app.resume.skills import retag_stale

    with runtime.get_session() as db:
        count = retag_stale(db, limit)
        db.commit()
        return count


@celery_app.task
def wipe_resume_text_task(older_than_days: int = 7) -> int:
    """Resume text is kept only until it is reviewed, and never longer than a week."""
    from app.services.resumes import wipe_old_text

    with runtime.get_session() as db:
        count = wipe_old_text(db, older_than_days)
        db.commit()
        return count


@celery_app.task
def send_queued_emails_task(batch: int = 100) -> int:
    from app.notifications.sender import send_due

    with runtime.get_session() as db:
        sent = send_due(db, batch=batch)
        db.commit()
        return sent


def _produce(fn, *args) -> int:
    with runtime.get_session() as db:
        count = fn(db, *args)
        db.commit()
        return count


@celery_app.task
def alerts_instant_task() -> int:
    from app.notifications.producers import run_alerts

    return _produce(run_alerts, "instant")


@celery_app.task
def alerts_daily_task() -> int:
    from app.notifications.producers import run_alerts

    return _produce(run_alerts, "daily")


@celery_app.task
def alerts_weekly_task() -> int:
    from app.notifications.producers import run_alerts

    return _produce(run_alerts, "weekly")


@celery_app.task
def digest_daily_task() -> int:
    from app.notifications.producers import run_digests

    return _produce(run_digests, "daily")


@celery_app.task
def digest_weekly_task() -> int:
    from app.notifications.producers import run_digests

    return _produce(run_digests, "weekly")


@celery_app.task
def reminders_task() -> int:
    from app.notifications.producers import run_reminders

    return _produce(run_reminders)
