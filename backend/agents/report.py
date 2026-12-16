"""Daily report and live health of the discovery engine, computed from stored data only."""

import time
from dataclasses import dataclass, field
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal

import redis
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models import (
    AgentConfiguration,
    AgentRun,
    AiUsage,
    Job,
    JobSource,
    JobSourceRecord,
    JobStatus,
    JobVerificationLog,
    RecordStatus,
)


@dataclass
class DailyReport:
    day: date
    target: int
    discovered: int = 0
    extracted: int = 0
    rejected: int = 0
    duplicates: int = 0
    published: int = 0
    awaiting_verification: int = 0
    sources_ok: int = 0
    sources_failed: int = 0
    ai_failures: int = 0
    ai_tokens: int = 0
    ai_cost_usd: Decimal = Decimal(0)
    duration_s: int = 0
    runs: int = 0
    by_source: list[dict] = field(default_factory=list)


def _bounds(day: date) -> tuple[datetime, datetime]:
    start = datetime(day.year, day.month, day.day, tzinfo=UTC)
    return start, start + timedelta(days=1)


def daily_report(db: Session, day: date) -> DailyReport:
    start, end = _bounds(day)
    config = db.get(AgentConfiguration, 1)
    report = DailyReport(day=day, target=config.daily_target if config else 50)
    runs = db.scalars(
        select(AgentRun).where(AgentRun.started_at >= start, AgentRun.started_at < end)
    ).all()
    for run in runs:
        c = run.counts or {}
        report.runs += 1
        report.discovered += c.get("discovered", 0)
        report.extracted += c.get("processed", 0)
        report.rejected += c.get("rejected", 0)
        report.duplicates += c.get("duplicates", 0)
        report.sources_failed += c.get("sources_failed", 0)
        report.sources_ok += c.get("sources_checked", 0) - c.get("sources_failed", 0)
        if run.finished_at:
            report.duration_s += int((run.finished_at - run.started_at).total_seconds())
    report.published = (
        db.scalar(
            select(func.count())
            .select_from(Job)
            .where(Job.published_at >= start, Job.published_at < end)
        )
        or 0
    )
    report.awaiting_verification = (
        db.scalar(
            select(func.count())
            .select_from(Job)
            .where(Job.status == JobStatus.pending_verification)
        )
        or 0
    )
    ai = db.execute(
        select(
            func.coalesce(func.sum(AiUsage.prompt_tokens + AiUsage.completion_tokens), 0),
            func.coalesce(func.sum(AiUsage.cost_usd), 0),
            func.count().filter(AiUsage.status != "ok"),
        ).where(AiUsage.created_at >= start, AiUsage.created_at < end)
    ).one()
    report.ai_tokens, report.ai_cost_usd, report.ai_failures = (
        int(ai[0]),
        Decimal(ai[1]),
        int(ai[2]),
    )
    rows = db.execute(
        select(
            JobSource.id,
            JobSource.kind,
            JobSource.identifier,
            JobSource.company_name,
            func.count(JobSourceRecord.id),
        )
        .join(JobSourceRecord, JobSourceRecord.source_id == JobSource.id)
        .where(JobSourceRecord.fetched_at >= start, JobSourceRecord.fetched_at < end)
        .group_by(JobSource.id)
        .order_by(func.count(JobSourceRecord.id).desc())
    ).all()
    published_by_source = dict(
        db.execute(
            select(Job.source_id, func.count())
            .where(Job.published_at >= start, Job.published_at < end)
            .group_by(Job.source_id)
        ).all()
    )
    report.by_source = [
        {
            "source_id": str(r[0]),
            "source": f"{r[1]}:{r[2]}",
            "company": r[3],
            "new_records": r[4],
            "published": published_by_source.get(r[0], 0),
        }
        for r in rows
    ]
    return report


def agent_health(db: Session, redis_client: redis.Redis) -> dict:
    config = db.get(AgentConfiguration, 1)
    now = datetime.now(UTC)
    last = db.scalar(select(AgentRun).order_by(AgentRun.started_at.desc()).limit(1))
    try:
        beat = redis_client.get("worker:heartbeat")
        queue = redis_client.llen("celery")
    except redis.RedisError:
        beat, queue = None, None
    records = dict(
        db.execute(
            select(JobSourceRecord.status, func.count()).group_by(JobSourceRecord.status)
        ).all()
    )
    week = now - timedelta(days=7)
    week_runs = db.scalars(select(AgentRun.counts).where(AgentRun.started_at >= week)).all()
    processed = sum((c or {}).get("processed", 0) for c in week_runs)
    duplicates = sum((c or {}).get("duplicates", 0) for c in week_runs)
    day_start = now.replace(hour=0, minute=0, second=0, microsecond=0)
    return {
        "state": str(config.state),
        "last_run": None
        if last is None
        else {
            "id": str(last.id),
            "status": last.status,
            "trigger": last.trigger,
            "started_at": last.started_at.isoformat(),
            "finished_at": last.finished_at.isoformat() if last.finished_at else None,
        },
        "worker_heartbeat_age_s": None if beat is None else int(time.time()) - int(beat),
        "queue_length": queue,
        "records": {s.value: int(records.get(s, 0)) for s in RecordStatus},
        "failed_sources": db.scalar(
            select(func.count())
            .select_from(JobSource)
            .where(JobSource.enabled.is_(True), JobSource.last_status == "error")
        )
        or 0,
        "duplicate_rate_7d": round(duplicates / processed, 3) if processed else 0.0,
        "verification_failures_24h": db.scalar(
            select(func.count())
            .select_from(JobVerificationLog)
            .where(
                JobVerificationLog.checked_at >= now - timedelta(hours=24),
                JobVerificationLog.outcome != "ok",
            )
        )
        or 0,
        "target_progress": {
            "published_today": db.scalar(
                select(func.count()).select_from(Job).where(Job.published_at >= day_start)
            )
            or 0,
            "target": config.daily_target,
        },
    }
