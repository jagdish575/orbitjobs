"""Admin overview and job management. Every change is audited; deletion is soft and reversible."""

from datetime import UTC, datetime, timedelta

import pytest
from sqlalchemy import func, select

from app.models import (
    AuditLog,
    Company,
    EmailNotification,
    JobPageView,
    JobStatus,
    OutboundClick,
    VerificationStatus,
)
from app.services.employer_jobs import get_apply_fetch
from tests.helpers import admin_login, verified_user
from tests.test_employer_jobs import FakeFetch
from tests.test_matching import JOB_SKILLS, job, profile

PW = "obsidian-lantern-93"


def audits(db, action: str) -> int:
    return db.scalar(select(func.count()).select_from(AuditLog).where(AuditLog.action == action))


@pytest.fixture
def admin(client, db, app):
    app.dependency_overrides[get_apply_fetch] = FakeFetch
    admin_login(client, db, "mod@example.com", PW, role="admin")
    return client


def diff(after: dict, before: dict, *path):
    a, b = after, before
    for key in path:
        a, b = a[key], b[key]
    return a - b


def test_overview_counts(admin, db, outbox):
    before = admin.get("/api/admin/overview").json()
    assert before["job_page_views_30d"] == 0 or isinstance(before["job_page_views_30d"], int)
    company = Company(slug="ov", name="Ov", verification_status=VerificationStatus.pending)
    db.add(company)
    db.flush()
    a = job(db)
    b = job(db, title="Data Analyst", status="needs_review")
    db.add(JobPageView(job_id=a.id, day=datetime.now(UTC).date(), views=7))
    db.add(JobPageView(job_id=a.id, day=datetime.now(UTC).date() - timedelta(days=40), views=99))
    db.add(OutboundClick(job_id=a.id, ip_hash="x" * 64))
    db.add(
        EmailNotification(
            email="x@example.com",
            kind="welcome",
            locale="en",
            context={},
            dedupe_key="ov-1",
            transactional=True,
            status="failed",
            scheduled_for=datetime.now(UTC),
        )
    )
    db.flush()
    after = admin.get("/api/admin/overview").json()
    assert diff(after, before, "job_page_views_30d") == 7
    assert diff(after, before, "apply_clicks_30d") == 1
    assert diff(after, before, "companies", "pending") == 1
    assert diff(after, before, "jobs", "by_status", "active") == 1
    assert diff(after, before, "jobs", "pending_review") == 1
    assert diff(after, before, "email_7d", "failed") == 1
    assert len(after["series"]) == 30 and after["series"][-1]["views"] >= 7
    assert {"by_role", "by_status"} <= set(after["users"])
    assert "discovery_today" in after
    assert b.status == JobStatus.needs_review


def test_job_list_filters_and_detail(admin, db):
    a = job(db)
    job(db, title="Nurse", skills=["Nursing"], status="needs_review")
    listing = admin.get("/api/admin/jobs", params={"status": "needs_review"}).json()
    assert listing["total"] >= 1 and all(i["status"] == "needs_review" for i in listing["items"])
    assert admin.get("/api/admin/jobs", params={"q": a.title[:6]}).json()["total"] >= 1
    assert admin.get("/api/admin/jobs", params={"status": "bogus"}).status_code == 422
    detail = admin.get(f"/api/admin/jobs/{a.id}").json()
    assert detail["job"]["id"] == str(a.id)
    assert {"source_record", "processing_logs", "verification_logs", "duplicates"} <= set(detail)


def test_approve_sets_published_at(admin, db):
    pending = job(db, status="needs_review")
    pending.published_at = None
    db.flush()
    r = admin.post(f"/api/admin/jobs/{pending.id}/approve")
    assert r.status_code == 200 and r.json()["status"] == "active"
    db.refresh(pending)
    assert pending.published_at is not None and pending.review_reason is None
    assert admin.post(f"/api/admin/jobs/{pending.id}/approve").status_code == 409
    assert audits(db, "job.approve") == 1


def test_reject_expire_reverify_audited(admin, db):
    a, b, c = job(db, status="needs_review"), job(db, title="Analyst"), job(db, title="Nurse")
    assert admin.post(f"/api/admin/jobs/{a.id}/reject", json={}).status_code == 422
    r = admin.post(f"/api/admin/jobs/{a.id}/reject", json={"reason": "Not a real job"})
    assert r.status_code == 200 and r.json()["status"] == "rejected"
    assert admin.post(f"/api/admin/jobs/{b.id}/expire").json()["status"] == "expired"
    re = admin.post(f"/api/admin/jobs/{c.id}/reverify")
    assert re.status_code == 200 and re.json()["outcome"] == "ok"
    for action in ("job.reject", "job.expire", "job.reverify"):
        assert audits(db, action) == 1, action
    row = db.scalar(select(AuditLog).where(AuditLog.action == "job.reject"))
    assert row.target_id == str(a.id) and "Not a real job" in str(row.details)


def test_patch_validates_and_audits(admin, db):
    a = job(db)
    r = admin.patch(f"/api/admin/jobs/{a.id}", json={"title": "Senior Backend Engineer"})
    assert r.status_code == 200 and r.json()["title"] == "Senior Backend Engineer"
    assert admin.patch(f"/api/admin/jobs/{a.id}", json={"description": "short"}).status_code == 422
    assert admin.patch(f"/api/admin/jobs/{a.id}", json={"status": "active"}).status_code == 422
    assert audits(db, "job.update") == 1


def test_delete_hides_everywhere_and_restore_brings_back(admin, app, db, outbox):
    from fastapi.testclient import TestClient

    target = job(db)
    with TestClient(app, base_url="http://testserver") as candidate:
        # A candidate whose recommendations (cached for minutes) include the job.
        verified_user(candidate, outbox)
        profile(candidate, skills=JOB_SKILLS)
        recommended = candidate.get("/api/candidate/recommended").json()["items"]
        assert [i["slug"] for i in recommended] == [target.slug]

        r = admin.post(f"/api/admin/jobs/{target.id}/delete")
        assert r.status_code == 200 and r.json()["status"] == "deleted"
        db.refresh(target)
        assert target.status_before_delete == "active"
        assert candidate.get(f"/api/jobs/{target.slug}").status_code == 404
        listed = [j["slug"] for j in candidate.get("/api/jobs").json()["items"]]
        assert target.slug not in listed
        assert candidate.get("/api/candidate/recommended").json()["items"] == []
        assert admin.post(f"/api/admin/jobs/{target.id}/delete").status_code == 409

        assert admin.post(f"/api/admin/jobs/{target.id}/restore").json()["status"] == "active"
        assert candidate.get(f"/api/jobs/{target.slug}").status_code == 200
        assert [i["slug"] for i in candidate.get("/api/candidate/recommended").json()["items"]] == [
            target.slug
        ]
    assert audits(db, "job.delete") == 1 and audits(db, "job.restore") == 1


def test_candidates_and_public_sessions_are_refused(client, outbox, db):
    verified_user(client, outbox)
    assert client.get("/api/admin/overview").status_code == 403
    assert client.get("/api/admin/jobs").status_code == 403


def test_deleted_job_is_not_alerted(db):
    from app.notifications.producers import run_alerts
    from app.services import admin_jobs
    from tests.test_producers import NOW, alert, candidate, emails, published

    user = candidate(db)
    admin_jobs.delete(published(db))
    alert(db, user, {"q": "python"})
    db.flush()
    assert run_alerts(db, "instant", NOW) == 0 and emails(db, "job_alert") == []
