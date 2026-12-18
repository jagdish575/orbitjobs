"""Employer job posting: the same checks as discovered jobs, then moderation by company status."""

from datetime import UTC, datetime, timedelta

import pytest
from sqlalchemy import select

from agents.net import FetchError, FetchResult
from app.models import Company, EmployerProfile, Job, JobStatus, User, VerificationStatus
from app.services.employer_jobs import get_apply_fetch
from tests.helpers import admin_login, prime_csrf, verified_user
from tests.test_employer import ACME

DESCRIPTION = (
    "You will design, build and run the Python services behind our warehouse robots. "
    "We use FastAPI and PostgreSQL every day, and you will own features end to end."
)
JOB = {
    "title": "Senior Python Developer",
    "description": DESCRIPTION,
    "location_text": "Austin, TX",
    "country": "US",
    "city": "Austin",
    "workplace_type": "hybrid",
    "employment_type": "full_time",
    "experience_min": 3,
    "experience_max": 6,
    "salary_min": 120000,
    "salary_max": 150000,
    "salary_currency": "USD",
    "salary_period": "year",
    "application_url": "https://careers.acme.io/jobs/python-dev",
    "category": "software-development",
    "expires_in_days": 30,
}
ADMIN_PW = "obsidian-lantern-93"


class FakeFetch:
    def __init__(self):
        self.status: dict[str, int] = {}
        self.calls: list[str] = []

    def __call__(self, url, **_kw):
        self.calls.append(url)
        code = self.status.get(url, 200)
        if code == 0:
            raise FetchError("timeout", "timed out")
        return FetchResult(status=code, url=url, headers={}, body=b"<html></html>")


@pytest.fixture
def fetch(app):
    fake = FakeFetch()
    app.dependency_overrides[get_apply_fetch] = lambda: fake
    return fake


def employer(client, outbox, db, email="ravi@acme.io", company=ACME, status="verified"):
    verified_user(client, outbox, email=email, role="employer")
    client.put("/api/employer/profile", json=company)
    profile = db.scalar(select(EmployerProfile).join(User).where(User.email == email))
    db.get(Company, profile.company_id).verification_status = VerificationStatus(status)
    db.flush()
    prime_csrf(client)
    return profile.company_id


def post(client, **changes):
    return client.post("/api/employer/jobs", json={**JOB, **changes})


def test_verified_company_job_goes_live_with_skills(client, outbox, db, fetch):
    employer(client, outbox, db)
    r = post(client)
    assert r.status_code == 201, r.text
    body = r.json()
    assert body["status"] == "active" and body["review_reason"] is None
    assert {"python", "fastapi", "postgresql"} <= set(body["skills"])
    job = db.scalar(select(Job).where(Job.slug == body["slug"]))
    assert job.origin == "employer" and job.created_by is not None
    assert job.published_at is not None
    assert timedelta(days=29) < job.expires_at - datetime.now(UTC) <= timedelta(days=30)
    assert client.get(f"/api/jobs/{body['slug']}").status_code == 200


def test_pending_company_job_waits_for_review(client, outbox, db, fetch):
    employer(client, outbox, db, status="pending")
    body = post(client).json()
    assert body["status"] == "needs_review" and body["review_reason"] == "employer_unverified"
    assert client.get(f"/api/jobs/{body['slug']}").status_code == 404


def test_rejected_company_cannot_post(client, outbox, db, fetch):
    employer(client, outbox, db, status="rejected")
    r = post(client)
    assert r.status_code == 403 and r.json()["detail"]["code"] == "company_rejected"


@pytest.mark.parametrize(
    ("code", "reason"), [(404, "apply_url_unreachable"), (0, "apply_url_unreachable")]
)
def test_unreachable_apply_url_saves_a_draft(client, outbox, db, fetch, code, reason):
    employer(client, outbox, db)
    fetch.status[JOB["application_url"]] = code
    body = post(client).json()
    assert body["status"] == "draft" and body["review_reason"] == reason


def test_duplicate_in_company_is_a_draft(client, outbox, db, fetch):
    employer(client, outbox, db)
    assert post(client).json()["status"] == "active"
    again = post(client, application_url="https://careers.acme.io/jobs/python-dev-2").json()
    assert again["status"] == "draft" and again["review_reason"] == "duplicate"


def test_apply_url_listed_by_another_company_is_a_draft(client, outbox, db, fetch):
    other = Company(
        slug="other-co", name="Other Co", verification_status=VerificationStatus.unverified
    )
    db.add(other)
    db.flush()
    db.add(
        Job(
            slug="other-job",
            title="Other job",
            company_id=other.id,
            description="x" * 200,
            application_url=JOB["application_url"],
            canonical_url="https://careers.acme.io/jobs/python-dev",
            status=JobStatus.active,
        )
    )
    db.flush()
    employer(client, outbox, db)
    body = post(client).json()
    assert body["status"] == "draft" and body["review_reason"] == "duplicate"


def test_short_description_is_refused(client, outbox, db, fetch):
    employer(client, outbox, db)
    assert post(client, description="Too short.").status_code == 422
    assert post(client, expires_in_days=5).status_code == 422
    assert post(client, salary_min=200, salary_max=100).status_code == 422


def test_editing_reruns_the_checks(client, outbox, db, fetch):
    employer(client, outbox, db)
    job = post(client).json()
    fetch.status["https://careers.acme.io/jobs/moved"] = 410
    r = client.put(
        f"/api/employer/jobs/{job['id']}",
        json={**JOB, "application_url": "https://careers.acme.io/jobs/moved"},
    )
    assert r.status_code == 200
    assert r.json()["status"] == "draft" and r.json()["review_reason"] == "apply_url_unreachable"
    fixed = client.put(f"/api/employer/jobs/{job['id']}", json={**JOB, "title": "Python Developer"})
    assert fixed.json()["status"] == "active" and fixed.json()["slug"] == job["slug"]


def test_close_job(client, outbox, db, fetch):
    employer(client, outbox, db)
    job = post(client).json()
    r = client.post(f"/api/employer/jobs/{job['id']}/close")
    assert r.status_code == 200 and r.json()["status"] == "closed"
    listing = client.get("/api/employer/jobs").json()
    assert [j["status"] for j in listing["items"]] == ["closed"]


def test_another_companys_job_is_not_found(client, outbox, db, fetch):
    employer(client, outbox, db)
    job = post(client).json()
    client.post("/api/auth/logout")
    employer(
        client,
        outbox,
        db,
        email="mia@globex.io",
        company={
            **ACME,
            "company_name": "Globex",
            "company_email": "mia@globex.io",
            "company_website": "https://globex.io",
        },
    )
    assert client.get(f"/api/employer/jobs/{job['id']}").status_code == 404
    assert client.put(f"/api/employer/jobs/{job['id']}", json=JOB).status_code == 404
    assert client.post(f"/api/employer/jobs/{job['id']}/close").status_code == 404
    assert client.get("/api/employer/jobs").json()["items"] == []


def test_discovered_job_is_read_only(client, outbox, db, fetch):
    company_id = employer(client, outbox, db)
    found = Job(
        slug="found-job",
        title="Found",
        company_id=company_id,
        description="x" * 200,
        status=JobStatus.active,
        origin="discovery",
    )
    db.add(found)
    db.flush()
    assert client.get(f"/api/employer/jobs/{found.id}").status_code == 404
    assert client.put(f"/api/employer/jobs/{found.id}", json=JOB).status_code == 404
    assert client.get("/api/employer/jobs").json()["items"] == []


def test_rename_unverifies_and_admin_verify_republishes(client, outbox, db, fetch):
    company_id = employer(client, outbox, db)
    job = post(client).json()
    r = client.put("/api/employer/profile", json={**ACME, "company_name": "Acme Robotics Group"})
    assert r.json()["company"]["verification_status"] == "pending"
    row = db.get(Job, job["id"])
    db.refresh(row)
    assert row.status == JobStatus.needs_review and row.review_reason == "employer_unverified"

    client.post("/api/auth/logout")
    admin_login(client, db, "root@example.com", ADMIN_PW, role="admin")
    v = client.patch(f"/api/admin/companies/{company_id}/verification", json={"status": "verified"})
    assert v.status_code == 200
    db.refresh(row)
    assert row.status == JobStatus.active and row.review_reason is None


def test_unchanged_profile_save_keeps_verification(client, outbox, db, fetch):
    employer(client, outbox, db)
    r = client.put("/api/employer/profile", json={**ACME, "description": "New words."})
    assert r.json()["company"]["verification_status"] == "verified"


def test_expire_task_expires_overdue_jobs(client, outbox, db, fetch, monkeypatch):
    from workers import runtime, tasks

    employer(client, outbox, db)
    job = db.get(Job, post(client).json()["id"])
    job.expires_at = datetime.now(UTC) - timedelta(minutes=1)
    db.flush()
    monkeypatch.setattr(runtime, "get_session", lambda: _NoClose(db))
    assert tasks.expire_employer_jobs_task() == 1
    db.refresh(job)
    assert job.status == JobStatus.expired


class _NoClose:
    def __init__(self, db):
        self.db = db

    def __enter__(self):
        return self.db

    def __exit__(self, *exc):
        return False
