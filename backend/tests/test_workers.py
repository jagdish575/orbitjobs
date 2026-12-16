from contextlib import contextmanager
from datetime import UTC, datetime, timedelta

import pytest
from sqlalchemy import select

from app.models import AgentConfiguration, AgentRun, JobSource, JobSourceRecord
from tests.test_pipeline import greenhouse_payload
from workers import runtime, tasks
from workers.celery_app import celery_app


@pytest.fixture(autouse=True)
def wired(db, redis_client, monkeypatch):
    @contextmanager
    def session():
        yield db

    celery_app.conf.task_always_eager = True
    monkeypatch.setattr(runtime, "get_session", session)
    monkeypatch.setattr(runtime, "get_redis_client", lambda: redis_client)
    monkeypatch.setattr(runtime, "fetch", lambda url: greenhouse_payload(3))
    monkeypatch.setattr(
        runtime,
        "verify_fetch",
        lambda url, **kw: __import__("agents.net", fromlist=["FetchResult"]).FetchResult(
            200, url, {}, b""
        ),
    )
    db.add(JobSource(kind="greenhouse", identifier="wco", company_name="Worker Co", enabled=True))
    db.flush()
    yield
    celery_app.conf.task_always_eager = False


def config(db):
    return db.get(AgentConfiguration, 1)


def test_tick_runs_when_running_and_due(db):
    assert tasks.discovery_tick.delay().get() == "started"
    assert db.scalar(select(AgentRun).order_by(AgentRun.started_at.desc())).status == "completed"


@pytest.mark.parametrize("state", ["paused", "stopped"])
def test_tick_skips_when_not_running(db, state):
    config(db).state = state
    db.flush()
    assert tasks.discovery_tick.delay().get() == f"skipped:{state}"


def test_tick_skips_until_interval_elapsed(db):
    db.add(
        AgentRun(
            trigger="schedule",
            status="completed",
            finished_at=datetime.now(UTC) - timedelta(minutes=5),
        )
    )
    db.flush()
    assert tasks.discovery_tick.delay().get() == "skipped:not_due"


def test_lock_prevents_concurrent_runs(redis_client):
    redis_client.set(runtime.LOCK_KEY, "someone", ex=60)
    assert tasks.run_discovery_task.delay("manual").get() == "locked"


def test_pause_mid_run_cancels(db, monkeypatch):
    original = runtime.should_continue
    calls = {"n": 0}

    def pausing():
        calls["n"] += 1
        if calls["n"] == 3:
            config(db).state = "paused"
            db.flush()
        return original()

    monkeypatch.setattr(runtime, "should_continue", pausing)
    tasks.run_discovery_task.delay("manual").get()
    assert db.scalar(select(AgentRun).order_by(AgentRun.started_at.desc())).status == "cancelled"


def test_cancel_flag_stops_run(db, redis_client):
    redis_client.set(runtime.CANCEL_KEY, 1)
    tasks.run_discovery_task.delay("manual").get()
    assert db.scalar(select(AgentRun).order_by(AgentRun.started_at.desc())).status == "cancelled"
    assert not redis_client.exists(runtime.CANCEL_KEY)  # cleared after use


def test_retry_failed_requeues(db):
    source = db.scalar(select(JobSource))
    db.add(
        JobSourceRecord(
            source_id=source.id, external_id="x", raw={}, raw_hash="h", status="failed", attempts=3
        )
    )
    db.flush()
    assert tasks.retry_failed_task.delay().get() == 1
    record = db.scalar(select(JobSourceRecord).where(JobSourceRecord.external_id == "x"))
    assert record.status == "new" and record.attempts == 0


def test_heartbeat_written(redis_client):
    tasks.heartbeat.delay().get()
    assert redis_client.get(runtime.HEARTBEAT_KEY)


def test_beat_schedule_has_expected_tasks():
    names = {entry["task"] for entry in celery_app.conf.beat_schedule.values()}
    assert {
        "workers.tasks.discovery_tick",
        "workers.tasks.verify_task",
        "workers.tasks.heartbeat",
        "workers.tasks.publish_task",
    } <= names


def test_dedup_review_resolves_needs_review_jobs(db):
    from agents.normalize import canonical_url, content_hash
    from tests.factories import make_company, make_job

    acme = make_company(db, name="Dedup Co")
    text = "Build reliable payment services in Python with a friendly team. " * 4
    keep = make_job(
        db,
        acme,
        title="Backend Engineer",
        description=text,
        application_url="https://a.example/1",
        canonical_url=canonical_url("https://a.example/1"),
        content_hash=content_hash(acme.name, "Backend Engineer", "Berlin, Germany", text),
    )
    dupe = make_job(
        db,
        acme,
        title="Backend Engineer",
        description=text,
        application_url="https://b.example/9",
        status="needs_review",
    )
    unique = make_job(
        db,
        acme,
        title="Office Manager",
        description="Run our office. " * 12,
        application_url="https://c.example/3",
        status="needs_review",
    )
    assert tasks.dedup_review_task.delay().get() == {
        "duplicates": 1,
        "cleared": 1,
        "still_review": 0,
    }
    db.refresh(dupe)
    db.refresh(unique)
    assert (
        dupe.status == "rejected"
        and unique.status == "pending_verification"
        and keep.status == "active"
    )
