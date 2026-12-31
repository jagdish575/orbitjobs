"""Job page views (our own counter) and the employer's analytics: views, saves, Apply clicks."""

from datetime import UTC, date, datetime, timedelta

from sqlalchemy import select

from app.models import Job, JobPageView, JobStatus, OutboundClick, SavedJob, User
from app.services.employer_jobs import get_apply_fetch
from tests.helpers import prime_csrf, verified_user
from tests.test_employer_jobs import JOB, FakeFetch, employer
from tests.test_team import GLOBEX


def views(db, job_id) -> int:
    db.expire_all()
    return sum(r.views for r in db.scalars(select(JobPageView).where(JobPageView.job_id == job_id)))


def live_job(client, outbox, db, app, url=JOB["application_url"], **kw):
    app.dependency_overrides[get_apply_fetch] = FakeFetch
    employer(client, outbox, db, **kw)
    body = client.post("/api/employer/jobs", json={**JOB, "application_url": url}).json()
    assert body["status"] == "active"
    return db.get(Job, body["id"])


def test_view_counts_once_per_window(client, outbox, db, app, redis_client):
    job = live_job(client, outbox, db, app)
    client.cookies.clear()  # anonymous visitor, no CSRF token
    for _ in range(3):
        assert client.post(f"/api/jobs/{job.slug}/view").status_code == 204
    assert views(db, job.id) == 1
    for key in redis_client.scan_iter("pv:*"):  # the 30 minutes pass
        redis_client.delete(key)
    client.post(f"/api/jobs/{job.slug}/view")
    assert views(db, job.id) == 2
    assert not any("unknown" in k or "testclient" in k for k in redis_client.keys("pv:*"))


def test_bots_and_closed_jobs_are_not_counted(client, outbox, db, app):
    job = live_job(client, outbox, db, app)
    for agent in ("Googlebot/2.1", "facebookexternalhit preview", "SomeCrawler", "Slurp Spider"):
        r = client.post(f"/api/jobs/{job.slug}/view", headers={"User-Agent": agent})
        assert r.status_code == 204
    assert views(db, job.id) == 0
    job.status = JobStatus.closed
    db.flush()
    assert client.post(f"/api/jobs/{job.slug}/view").status_code == 204
    assert views(db, job.id) == 0
    assert client.post("/api/jobs/no-such-job/view").status_code == 404


def _activity(db, job, day_offset: int, n_views: int, n_clicks: int, saver_email=None):
    day = datetime.now(UTC).date() - timedelta(days=day_offset)
    db.add(JobPageView(job_id=job.id, day=day, views=n_views))
    at = datetime.combine(day, datetime.min.time(), tzinfo=UTC) + timedelta(hours=12)
    for _ in range(n_clicks):
        db.add(OutboundClick(job_id=job.id, ip_hash="x" * 64, created_at=at))
    if saver_email:
        saver = db.scalar(select(User).where(User.email == saver_email))
        db.add(SavedJob(user_id=saver.id, job_id=job.id, created_at=at))
    db.flush()


def test_stats_totals_series_and_isolation(client, outbox, db, app):
    job = live_job(client, outbox, db, app)
    client.post("/api/auth/logout")
    verified_user(client, outbox, email="cand@example.com")
    client.post("/api/auth/logout")
    other = live_job(
        client,
        outbox,
        db,
        app,
        url="https://globex.io/jobs/1",
        email="boss@globex.io",
        company=GLOBEX,
    )
    _activity(db, job, 0, 5, 2, saver_email="cand@example.com")
    _activity(db, job, 3, 4, 1)
    _activity(db, job, 40, 100, 9)  # outside 30 days
    _activity(db, other, 0, 50, 7)

    client.post("/api/auth/logout")
    from tests.helpers import login

    login(client, email="ravi@acme.io")
    prime_csrf(client)
    body = client.get("/api/employer/stats", params={"days": 30}).json()
    assert body["totals"] == {"views": 9, "saves": 1, "apply_clicks": 3}
    assert [j["id"] for j in body["jobs"]] == [str(job.id)]
    assert body["jobs"][0]["views"] == 9 and body["jobs"][0]["apply_clicks"] == 3
    series = body["series"]
    assert len(series) == 30
    assert series[-1]["day"] == date.today().isoformat() or series[-1]["day"] == (
        datetime.now(UTC).date().isoformat()
    )
    assert sum(d["views"] for d in series) == 9
    assert sum(1 for d in series if d["views"] == 0) == 28
    assert "applicants" not in str(body).lower()
    assert client.get("/api/employer/stats", params={"days": 90}).json()["totals"]["views"] == 109
    assert client.get("/api/employer/stats", params={"days": 12}).status_code == 422


def test_history_lists_closed_and_expired_jobs(client, outbox, db, app):
    job = live_job(client, outbox, db, app)
    second = client.post(
        "/api/employer/jobs",
        json={**JOB, "title": "Data Engineer", "application_url": "https://careers.acme.io/de"},
    ).json()
    client.post(f"/api/employer/jobs/{job.id}/close")
    db.get(Job, second["id"]).status = JobStatus.expired
    db.flush()
    third = client.post(
        "/api/employer/jobs",
        json={**JOB, "title": "QA Lead", "application_url": "https://careers.acme.io/qa"},
    ).json()
    history = client.get("/api/employer/history").json()["items"]
    assert sorted(h["status"] for h in history) == ["closed", "expired"]
    assert third["id"] not in {h["id"] for h in history}
    assert all(h["published_at"] and h["closed_at"] for h in history)
