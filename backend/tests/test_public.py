from sqlalchemy import select

from app.models import ContactMessage, NewsletterSubscriber
from tests.factories import make_company, make_job
from tests.helpers import prime_csrf, token_from


def test_stats_empty_database(client):
    assert client.get("/api/stats").json() == {
        "active_jobs": 0,
        "companies": 0,
        "countries": 0,
        "jobs_added_7d": 0,
    }


def test_stats_count_public_jobs_only(client, db):
    acme = make_company(db, name="Acme")
    make_job(db, acme, country="DE")
    make_job(db, acme, country="US", days_ago=10)
    make_job(db, status="rejected", country="FR")
    assert client.get("/api/stats").json() == {
        "active_jobs": 2,
        "companies": 1,
        "countries": 2,
        "jobs_added_7d": 1,
    }


def test_categories_include_taxonomy_with_counts(client, db):
    make_job(db, category="healthcare")
    cats = {c["slug"]: c for c in client.get("/api/categories").json()}
    assert cats["healthcare"]["active_jobs"] == 1
    assert cats["software-development"]["active_jobs"] == 0
    assert cats["healthcare"]["name_key"] == "categories.healthcare"


def test_companies_list_only_with_jobs_or_verified(client, db):
    hiring = make_company(db, name="Hiring Co", verification_status="pending")
    make_job(db, hiring)
    make_company(db, name="Verified Idle", verification_status="verified")
    make_company(db, name="Pending Idle", verification_status="pending")
    names = [c["name"] for c in client.get("/api/companies").json()["items"]]
    assert names == ["Hiring Co", "Verified Idle"]


def test_company_detail_with_jobs(client, db):
    acme = make_company(db, name="Acme")
    job = make_job(db, acme)
    make_job(db, acme, status="rejected")
    body = client.get(f"/api/companies/{acme.slug}").json()
    assert body["company"]["name"] == "Acme"
    assert [j["slug"] for j in body["jobs"]] == [job.slug]


def test_unlisted_company_detail_404(client, db):
    idle = make_company(db, name="Idle", verification_status="pending")
    assert client.get(f"/api/companies/{idle.slug}").status_code == 404


def test_newsletter_double_opt_in(client, outbox, db):
    prime_csrf(client)
    assert (
        client.post(
            "/api/newsletter", json={"email": "Reader@Example.com", "locale": "fr"}
        ).status_code
        == 202
    )
    sub = db.scalar(select(NewsletterSubscriber))
    assert sub.email == "reader@example.com" and sub.confirmed_at is None
    token = token_from(outbox.last(to="reader@example.com"))
    assert "/fr/newsletter/confirm?token=" in outbox.last(to="reader@example.com").text
    assert client.post("/api/newsletter/confirm", json={"token": token}).status_code == 200
    db.refresh(sub)
    assert sub.confirmed_at is not None


def test_newsletter_rate_limited(client):
    prime_csrf(client)
    codes = [
        client.post(
            "/api/newsletter", json={"email": f"r{i}@example.com", "locale": "en"}
        ).status_code
        for i in range(6)
    ]
    assert codes[-1] == 429


def test_contact_stored_and_rate_limited(client, db):
    prime_csrf(client)
    msg = {"name": "Sam", "email": "sam@example.com", "subject": "Hello", "message": "Hi there"}
    codes = [client.post("/api/contact", json=msg).status_code for _ in range(4)]
    assert codes == [202, 202, 202, 429]
    assert len(db.scalars(select(ContactMessage)).all()) == 3


def test_contact_honeypot_discards(client, db):
    prime_csrf(client)
    msg = {
        "name": "Bot",
        "email": "b@example.com",
        "subject": "x",
        "message": "spam",
        "website": "http://spam",
    }
    assert client.post("/api/contact", json=msg).status_code == 202
    assert db.scalars(select(ContactMessage)).all() == []


def test_contact_message_length_capped(client):
    prime_csrf(client)
    msg = {"name": "Sam", "email": "sam@example.com", "subject": "Hi", "message": "x" * 5001}
    assert client.post("/api/contact", json=msg).status_code == 422
