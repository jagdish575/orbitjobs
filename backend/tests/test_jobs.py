import pytest
from sqlalchemy import func, select

from app.models import OutboundClick
from tests.factories import make_company, make_job


def _slugs(client, **params):
    response = client.get("/api/jobs", params=params)
    assert response.status_code == 200, response.text
    return {item["slug"] for item in response.json()["items"]}


def test_empty_database_returns_zero(client):
    body = client.get("/api/jobs").json()
    assert body == {"items": [], "total": 0, "page": 1, "page_size": 20}


def test_only_public_statuses_listed(client, db):
    live = make_job(db, status="active")
    verified = make_job(db, status="verified")
    for status in ("rejected", "pending_verification", "needs_review", "expired", "closed"):
        make_job(db, status=status)
    assert _slugs(client) == {live.slug, verified.slug}


def test_text_search_matches_title_and_description(client, db):
    py = make_job(db, title="Senior Python Developer")
    desc = make_job(db, title="Backend Engineer", description="Heavy use of Python and SQL")
    make_job(db, title="Nurse")
    assert _slugs(client, q="python") == {py.slug, desc.slug}


def test_fuzzy_title_match(client, db):
    job = make_job(db, title="Kubernetes Platform Engineer")
    assert job.slug in _slugs(client, q="kubernets")


@pytest.mark.parametrize(
    "q,title",
    [
        ("مهندس", "مهندس برمجيات"),
        ("डेवलपर", "जावा डेवलपर"),
        ("开发", "软件开发工程师"),
        ("🚀", "Rocket 🚀 engineer"),
    ],
)
def test_non_latin_queries_work(client, db, q, title):
    job = make_job(db, title=title)
    assert job.slug in _slugs(client, q=q)


def test_query_length_capped(client):
    assert client.get("/api/jobs", params={"q": "x" * 201}).status_code == 422


def test_like_wildcards_are_literal(client, db):
    make_job(db, title="Data Analyst")
    assert _slugs(client, q="%") == set()


def test_filters(client, db):
    acme = make_company(db, name="Acme")
    remote = make_job(
        db,
        acme,
        workplace_type="remote",
        country="US",
        location_text="Remote, US",
        employment_type="contract",
        skills=["Go"],
        experience_min=5,
        experience_max=8,
        salary_min=100000,
        salary_max=140000,
        salary_currency="USD",
        salary_period="year",
        category="software-development",
    )
    old = make_job(db, days_ago=40, country="IN", location_text="Pune, India", city="Pune")
    assert _slugs(client, workplace="remote") == {remote.slug}
    assert _slugs(client, country="us") == {remote.slug}
    assert _slugs(client, company=acme.slug) == {remote.slug}
    assert _slugs(client, skill="go") == {remote.slug}
    assert _slugs(client, employment="contract") == {remote.slug}
    assert _slugs(client, exp_min=6, exp_max=10) == {remote.slug, old.slug}
    assert _slugs(client, exp_min=9) == {old.slug}
    assert _slugs(client, salary_min=120000, salary_currency="USD") == {remote.slug}
    assert _slugs(client, salary_min=150000, salary_currency="USD") == set()
    assert _slugs(client, salary_min=1000, salary_currency="EUR") == set()
    assert _slugs(client, posted_within=7) == {remote.slug}
    assert _slugs(client, location="pune") == {old.slug}
    assert _slugs(client, category="software-development") == {remote.slug}


def test_salary_filter_requires_currency(client):
    assert client.get("/api/jobs", params={"salary_min": 1000}).status_code == 422


def test_invalid_enum_filter_rejected(client):
    assert client.get("/api/jobs", params={"workplace": "moon"}).status_code == 422


def test_pagination(client, db):
    for i in range(25):
        make_job(db, days_ago=i)
    first = client.get("/api/jobs", params={"page_size": 10}).json()
    third = client.get("/api/jobs", params={"page_size": 10, "page": 3}).json()
    assert first["total"] == 25 and len(first["items"]) == 10 and len(third["items"]) == 5
    assert client.get("/api/jobs", params={"page_size": 51}).status_code == 422


def test_sort_newest_and_salary(client, db):
    old = make_job(db, days_ago=5, salary_min=1, salary_max=200, salary_currency="USD")
    new = make_job(db, days_ago=0, salary_min=1, salary_max=100, salary_currency="USD")
    nosal = make_job(db, days_ago=1)
    newest = [i["slug"] for i in client.get("/api/jobs", params={"sort": "newest"}).json()["items"]]
    assert newest == [new.slug, nosal.slug, old.slug]
    by_salary = [
        i["slug"] for i in client.get("/api/jobs", params={"sort": "salary"}).json()["items"]
    ]
    assert by_salary == [old.slug, new.slug, nosal.slug]


def test_job_card_shape(client, db):
    make_job(
        db,
        skills=["Python"],
        salary_min=50,
        salary_max=60,
        salary_currency="EUR",
        salary_period="hour",
    )
    item = client.get("/api/jobs").json()["items"][0]
    assert item["salary"] == {"min": 50, "max": 60, "currency": "EUR", "period": "hour"}
    assert item["skills"] == ["Python"]
    assert set(item["company"]) == {"name", "slug", "logo_url"}


def test_job_detail(client, db):
    job = make_job(
        db,
        application_url="https://jobs.acme.io/apply/1",
        source_url="https://boards.greenhouse.io/acme/jobs/1",
    )
    body = client.get(f"/api/jobs/{job.slug}").json()
    assert body["application_domain"] == "jobs.acme.io"
    assert body["source_domain"] == "boards.greenhouse.io"
    assert body["status"] == "active"
    assert "application_url" not in body


def test_expired_job_detail_visible_without_apply(client, db):
    job = make_job(db, status="expired")
    body = client.get(f"/api/jobs/{job.slug}").json()
    assert body["status"] == "expired"
    assert body["application_domain"] is None
    assert client.get(f"/api/jobs/{job.slug}/apply", follow_redirects=False).status_code == 404


def test_rejected_job_detail_404(client, db):
    job = make_job(db, status="rejected")
    assert client.get(f"/api/jobs/{job.slug}").status_code == 404


def test_apply_redirects_and_records_click(client, db):
    job = make_job(db, application_url="https://jobs.acme.io/apply/1?ref=x")
    response = client.get(f"/api/jobs/{job.slug}/apply", follow_redirects=False)
    assert response.status_code == 302
    assert response.headers["location"] == "https://jobs.acme.io/apply/1?ref=x"
    clicks = db.scalar(
        select(func.count()).select_from(OutboundClick).where(OutboundClick.job_id == job.id)
    )
    assert clicks == 1


@pytest.mark.parametrize(
    "url", [None, "javascript:alert(1)", "data:text/html,hi", "ftp://x.io/a", "//evil.com/x"]
)
def test_apply_refuses_unsafe_or_missing_url(client, db, url):
    job = make_job(db, application_url=url)
    assert client.get(f"/api/jobs/{job.slug}").json()["application_domain"] is None
    assert client.get(f"/api/jobs/{job.slug}/apply", follow_redirects=False).status_code == 404
