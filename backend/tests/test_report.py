import time
from datetime import UTC, datetime, timedelta
from decimal import Decimal

from agents.report import agent_health, daily_report
from app.models import AgentRun, AiUsage, JobVerificationLog
from tests.factories import make_job
from workers.runtime import HEARTBEAT_KEY


def test_empty_day_is_all_zeros(db):
    report = daily_report(db, datetime.now(UTC).date())
    assert report.discovered == report.published == report.rejected == report.duplicates == 0
    assert report.ai_cost_usd == 0 and report.target == 50 and report.by_source == []


def test_report_aggregates_runs_jobs_and_ai(db):
    now = datetime.now(UTC)
    db.add_all(
        [
            AgentRun(
                trigger="schedule",
                status="completed",
                started_at=now - timedelta(minutes=10),
                finished_at=now - timedelta(minutes=8),
                counts={
                    "discovered": 120,
                    "new": 30,
                    "processed": 30,
                    "rejected": 4,
                    "duplicates": 6,
                    "published": 20,
                    "sources_checked": 10,
                    "sources_failed": 1,
                },
            ),
            AgentRun(
                trigger="manual",
                status="completed",
                started_at=now - timedelta(minutes=5),
                finished_at=now - timedelta(minutes=4),
                counts={
                    "discovered": 50,
                    "new": 5,
                    "processed": 5,
                    "rejected": 1,
                    "duplicates": 0,
                    "published": 3,
                    "sources_checked": 5,
                    "sources_failed": 0,
                },
            ),
            AiUsage(
                provider="euri",
                model="m",
                operation="job_facts",
                prompt_tokens=100,
                completion_tokens=20,
                cost_usd=Decimal("0.002"),
                status="ok",
            ),
            AiUsage(provider="euri", model="m", operation="job_facts", status="rate_limited"),
        ]
    )
    make_job(db, status="pending_verification")
    db.flush()
    report = daily_report(db, now.date())
    assert (report.discovered, report.extracted, report.rejected, report.duplicates) == (
        170,
        35,
        5,
        6,
    )
    assert (report.sources_ok, report.sources_failed) == (14, 1)
    assert report.awaiting_verification == 1
    assert (
        report.ai_failures == 1
        and report.ai_tokens == 120
        and report.ai_cost_usd == Decimal("0.002")
    )
    assert report.duration_s == 180


def test_published_counts_jobs_published_that_day(db):
    make_job(db, published_at=datetime.now(UTC))
    make_job(db, published_at=datetime.now(UTC) - timedelta(days=2))
    assert daily_report(db, datetime.now(UTC).date()).published == 1


def test_health_reports_state_heartbeat_and_progress(db, redis_client):
    redis_client.set(HEARTBEAT_KEY, int(time.time()) - 30)
    make_job(db, published_at=datetime.now(UTC))
    job = make_job(db)
    db.add(JobVerificationLog(job_id=job.id, outcome="error"))
    db.flush()
    health = agent_health(db, redis_client)
    assert health["state"] == "running"
    assert 25 <= health["worker_heartbeat_age_s"] <= 60
    assert health["target_progress"] == {"published_today": 1, "target": 50}
    assert health["verification_failures_24h"] == 1
    assert set(health["records"]) >= {"new", "ready", "failed"}


def test_health_without_heartbeat(db, redis_client):
    assert agent_health(db, redis_client)["worker_heartbeat_age_s"] is None
