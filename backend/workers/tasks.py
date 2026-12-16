"""Celery tasks. Each is a thin wrapper around agents.* functions."""

import time
from datetime import UTC, datetime, timedelta

from sqlalchemy import select, update
from sqlalchemy.exc import OperationalError

from agents.pipeline import publish_ready, run_discovery
from agents.verify import reverify_active
from ai_engine import get_provider
from app.models import AgentConfiguration, AgentRun, JobSourceRecord, RecordStatus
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
