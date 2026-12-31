"""Regression tests for the Phase 4 final review's Important findings."""

import threading
import time
import uuid

import pytest
from fastapi import HTTPException
from sqlalchemy import select

from app.models import Job, User
from app.services import admin_jobs
from tests.helpers import verified_user
from tests.test_employer_jobs import JOB, employer, fetch  # noqa: F401 - fixture
from tests.test_matching import job as make_matching_job


def test_rejected_job_cannot_be_closed_and_revived(client, outbox, db, fetch):  # noqa: F811
    employer(client, outbox, db)
    posted = client.post("/api/employer/jobs", json=JOB).json()
    admin_jobs.reject(db.get(Job, posted["id"]))
    db.flush()
    close = client.post(f"/api/employer/jobs/{posted['id']}/close")
    assert close.status_code == 409 and close.json()["detail"]["code"] == "job_rejected"
    assert client.put(f"/api/employer/jobs/{posted['id']}", json=JOB).status_code == 409
    db.refresh(db.get(Job, posted["id"]))
    assert str(db.get(Job, posted["id"]).status) == "rejected"


def test_parallel_wrong_codes_stop_at_the_limit(db, redis_client, monkeypatch):
    """The failure count is taken before the code is checked, so a burst can't exceed it."""
    from app.api import admin_auth
    from app.core import mfa

    user = User(id=uuid.uuid4(), email="burst@example.com", password_hash="x", full_name="B")
    tried = []

    def slow_wrong(secret, code):
        tried.append(code)
        time.sleep(0.2)  # every request is "in flight" at once
        return None

    monkeypatch.setattr(mfa, "matching_step", slow_wrong)
    outcomes = []

    def attempt(i):
        try:
            admin_auth._check_code(redis_client, user, "JBSWY3DPEHPK3PXP", f"{i:06d}")
        except HTTPException as err:
            outcomes.append(err.status_code)

    threads = [threading.Thread(target=attempt, args=(i,)) for i in range(12)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    assert len(tried) <= admin_auth.CODE_ATTEMPTS
    assert outcomes.count(429) >= 12 - admin_auth.CODE_ATTEMPTS


def test_code_routes_are_rate_limited_per_ip(app):
    paths = {"/api/admin/auth/mfa", "/api/admin/auth/mfa/setup"}
    schema = app.openapi()["paths"]
    assert paths <= set(schema)
    from app.api import admin_auth

    for route in admin_auth.router.routes:
        if route.path in ("/admin/auth/mfa", "/admin/auth/mfa/setup"):
            names = [d.call.__qualname__ for d in route.dependant.dependencies if d.call]
            assert any("rate_limit" in n for n in names), route.path


@pytest.fixture
def candidate_with_saved_job(client, outbox, db):
    target = make_matching_job(db)
    verified_user(client, outbox)
    assert client.put(f"/api/candidate/saved/{target.slug}").status_code == 204
    assert client.post(f"/api/candidate/views/{target.slug}").status_code == 204
    return target


def test_deleted_job_leaves_saved_and_viewed_lists(client, db, candidate_with_saved_job):
    target = candidate_with_saved_job
    admin_jobs.delete(target)
    db.flush()
    assert client.get("/api/candidate/saved").json()["items"] == []
    assert client.get("/api/candidate/views").json()["items"] == []


def test_unsave_works_whatever_the_job_status(client, db, candidate_with_saved_job):
    from app.models import SavedJob

    target = candidate_with_saved_job
    admin_jobs.delete(target)
    db.flush()
    assert client.delete(f"/api/candidate/saved/{target.slug}").status_code == 204
    assert db.scalar(select(SavedJob).where(SavedJob.job_id == target.id)) is None
