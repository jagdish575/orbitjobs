from datetime import UTC, datetime, timedelta

import pytest
from sqlalchemy import select

from agents.net import FetchError, FetchResult
from agents.verify import reverify_active, verify_apply_url
from app.models import JobVerificationLog
from tests.factories import make_job


def responder(status=None, error=None):
    def fetch(url, **kw):
        if error:
            raise FetchError(error)
        return FetchResult(status, url, {}, b"")

    return fetch


@pytest.mark.parametrize(
    "status,error,outcome",
    [
        (200, None, "ok"),
        (302, None, "ok"),
        (404, None, "gone"),
        (410, None, "gone"),
        (500, None, "error"),
        (403, None, "error"),
        (None, "timeout", "error"),
        (None, "blocked_ip", "blocked"),
        (None, "scheme", "blocked"),
    ],
)
def test_verify_outcomes(status, error, outcome):
    assert (
        verify_apply_url("https://jobs.example.com/1", fetch=responder(status, error)).outcome
        == outcome
    )


def test_error_detail_keeps_the_cause():
    def fetch(url, **kw):
        raise FetchError("network", "jobs.example.com: ConnectError")

    result = verify_apply_url("https://jobs.example.com/1", fetch=fetch)
    assert result.detail == "network: jobs.example.com: ConnectError"


def test_unsafe_url_is_blocked_without_fetching():
    called = []
    result = verify_apply_url("javascript:alert(1)", fetch=lambda *a, **k: called.append(1))
    assert result.outcome == "blocked" and not called


def old_job(db, **kw):
    return make_job(db, last_verified_at=datetime.now(UTC) - timedelta(days=3), **kw)


def test_single_404_does_not_expire(db):
    job = old_job(db)
    reverify_active(db, interval_minutes=60, fetch=responder(404))
    db.refresh(job)
    assert job.status == "active"
    assert (
        db.scalar(select(JobVerificationLog.outcome).where(JobVerificationLog.job_id == job.id))
        == "gone"
    )


def test_two_404s_expire(db):
    job = old_job(db)
    reverify_active(db, interval_minutes=0, fetch=responder(404))
    reverify_active(db, interval_minutes=0, fetch=responder(404))
    db.refresh(job)
    assert job.status == "expired"


def test_three_errors_need_review(db):
    job = old_job(db)
    for _ in range(3):
        reverify_active(db, interval_minutes=0, fetch=responder(500))
    db.refresh(job)
    assert job.status == "needs_review"


def test_blocked_needs_review_immediately(db):
    job = old_job(db)
    reverify_active(db, interval_minutes=0, fetch=responder(error="blocked_ip"))
    db.refresh(job)
    assert job.status == "needs_review"


def test_ok_updates_last_verified(db):
    job = old_job(db)
    reverify_active(db, interval_minutes=0, fetch=responder(200))
    db.refresh(job)
    assert job.last_verified_at > datetime.now(UTC) - timedelta(minutes=1)


def test_recently_verified_jobs_skipped(db):
    job = make_job(db, last_verified_at=datetime.now(UTC))
    counts = reverify_active(db, interval_minutes=60, fetch=responder(404))
    assert counts["checked"] == 0
    db.refresh(job)
    assert job.status == "active"
