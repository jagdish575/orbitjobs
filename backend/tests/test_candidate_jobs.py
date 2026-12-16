from app.models import JobView
from tests.factories import make_job
from tests.helpers import verified_user


def test_save_is_idempotent_and_listed(client, outbox, db):
    job = make_job(db)
    verified_user(client, outbox)
    assert client.put(f"/api/candidate/saved/{job.slug}").status_code == 204
    assert client.put(f"/api/candidate/saved/{job.slug}").status_code == 204
    items = client.get("/api/candidate/saved").json()["items"]
    assert [i["slug"] for i in items] == [job.slug] and items[0]["open"] is True
    assert client.delete(f"/api/candidate/saved/{job.slug}").status_code == 204
    assert client.get("/api/candidate/saved").json()["items"] == []


def test_saved_expired_job_is_marked_closed(client, outbox, db):
    job = make_job(db)
    verified_user(client, outbox)
    client.put(f"/api/candidate/saved/{job.slug}")
    job.status = "expired"
    db.flush()
    assert client.get("/api/candidate/saved").json()["items"][0]["open"] is False


def test_unknown_or_hidden_job_cannot_be_saved(client, outbox, db):
    hidden = make_job(db, status="pending_verification")
    verified_user(client, outbox)
    assert client.put("/api/candidate/saved/nope").status_code == 404
    assert client.put(f"/api/candidate/saved/{hidden.slug}").status_code == 404


def test_views_keep_the_latest_fifty(client, outbox, db):
    jobs = [make_job(db) for _ in range(51)]
    verified_user(client, outbox)
    for j in jobs:
        assert client.post(f"/api/candidate/views/{j.slug}").status_code == 204
    assert db.query(JobView).count() == 50
    recent = client.get("/api/candidate/views", params={"limit": 6}).json()["items"]
    assert [r["slug"] for r in recent] == [j.slug for j in reversed(jobs)][:6]
    client.post(f"/api/candidate/views/{jobs[10].slug}")  # viewing again moves it to the top
    assert (
        client.get("/api/candidate/views", params={"limit": 1}).json()["items"][0]["slug"]
        == jobs[10].slug
    )


def test_applications_track_status_and_notes(client, outbox, db):
    job = make_job(db)
    verified_user(client, outbox)
    r = client.put(f"/api/candidate/applications/{job.slug}", json={"status": "applied"})
    assert r.status_code == 200 and r.json()["status"] == "applied"
    r = client.put(
        f"/api/candidate/applications/{job.slug}",
        json={"status": "interviewing", "notes": "Call on Monday"},
    )
    assert r.json()["status"] == "interviewing" and r.json()["notes"] == "Call on Monday"
    assert (
        client.put(f"/api/candidate/applications/{job.slug}", json={"status": "hired"}).status_code
        == 422
    )
    assert (
        client.put(
            f"/api/candidate/applications/{job.slug}", json={"status": "offer", "notes": "x" * 2001}
        ).status_code
        == 422
    )
    listed = client.get("/api/candidate/applications", params={"status": "interviewing"}).json()
    assert [a["job"]["slug"] for a in listed["items"]] == [job.slug]
    assert client.get("/api/candidate/applications", params={"status": "bogus"}).status_code == 422
    assert client.delete(f"/api/candidate/applications/{job.slug}").status_code == 204
    assert client.get("/api/candidate/applications").json()["items"] == []


def test_expired_job_application_still_listed(client, outbox, db):
    job = make_job(db)
    verified_user(client, outbox)
    client.put(f"/api/candidate/applications/{job.slug}", json={"status": "applied"})
    job.status = "expired"
    db.flush()
    item = client.get("/api/candidate/applications").json()["items"][0]
    assert item["job"]["open"] is False


def test_other_users_see_nothing(client, outbox, db):
    job = make_job(db)
    verified_user(client, outbox)
    client.put(f"/api/candidate/saved/{job.slug}")
    client.put(f"/api/candidate/applications/{job.slug}", json={"status": "applied"})
    client.post("/api/auth/logout")
    verified_user(client, outbox, email="other@example.com")
    assert client.get("/api/candidate/saved").json()["items"] == []
    assert client.get("/api/candidate/applications").json()["items"] == []
    assert client.get("/api/candidate/summary").json()["saved"] == 0


def test_summary(client, outbox, db):
    a, b = make_job(db), make_job(db)
    verified_user(client, outbox)
    client.put(f"/api/candidate/saved/{a.slug}")
    client.put(f"/api/candidate/applications/{a.slug}", json={"status": "applied"})
    client.put(f"/api/candidate/applications/{b.slug}", json={"status": "offer"})
    client.post(f"/api/candidate/views/{b.slug}")
    s = client.get("/api/candidate/summary").json()
    assert s["saved"] == 1
    assert s["applications_by_status"] == {"applied": 1, "offer": 1}
    assert [v["slug"] for v in s["recent_views"]] == [b.slug]
    assert s["has_resume"] is False


def test_employer_gets_403(client, outbox, db):
    verified_user(client, outbox, email="boss@example.com", role="employer")
    assert client.get("/api/candidate/saved").status_code == 403
