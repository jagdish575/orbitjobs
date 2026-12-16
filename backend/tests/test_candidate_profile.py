import io

from PIL import Image

from app.models import CandidateProfile, User
from app.services.profile import completion_percent
from tests.helpers import verified_user

FULL_PROFILE = {
    "headline": "Backend engineer building data platforms",
    "phone": "+49 30 1234567",
    "country": "DE",
    "city": "Berlin",
    "current_title": "Senior Python Developer",
    "years_experience": 7,
    "summary": "I build reliable APIs.",
    "experience": [
        {
            "title": "Python Developer",
            "company": "Acme",
            "start": "2019-01",
            "end": None,
            "current": True,
            "description": "APIs",
        }
    ],
    "education": [
        {
            "institution": "TU Berlin",
            "degree": "BSc",
            "field": "CS",
            "start_year": 2012,
            "end_year": 2016,
        }
    ],
    "certifications": [{"name": "AWS SAA", "issuer": "AWS", "year": 2022}],
    "skills": ["Python", "PostgreSQL", "FastAPI"],
    "portfolio_url": "https://jane.dev",
    "linkedin_url": "https://www.linkedin.com/in/jane",
    "github_url": "https://github.com/jane",
    "preferred_titles": ["Staff Engineer"],
    "preferred_industries": ["Software"],
    "preferred_countries": ["DE", "NL"],
    "preferred_salary_min": 90000,
    "preferred_salary_currency": "EUR",
    "preferred_salary_period": "year",
    "employment_types": ["full_time"],
    "workplace_types": ["remote", "hybrid"],
    "availability": "1_month",
}


def _png_bytes(size=(64, 64)) -> bytes:
    buf = io.BytesIO()
    Image.new("RGB", size, (37, 99, 255)).save(buf, "PNG")
    return buf.getvalue()


def test_empty_profile_scores_zero():
    assert completion_percent(CandidateProfile(), User(full_name="")) == 0


def test_get_profile_creates_empty_profile(client, outbox):
    verified_user(client, outbox)
    body = client.get("/api/candidate/profile").json()
    assert body["full_name"] == "Jane Doe"
    assert body["completion_percent"] == 5
    assert body["skills"] == []


def test_full_profile_scores_100(client, outbox):
    verified_user(client, outbox)
    assert client.put("/api/candidate/profile", json=FULL_PROFILE).status_code == 200
    files = {"file": ("me.png", _png_bytes(), "image/png")}
    assert client.post("/api/candidate/profile/photo", files=files).status_code == 200
    body = client.get("/api/candidate/profile").json()
    assert body["completion_percent"] == 100
    assert body["photo_url"].startswith("/api/media/")
    assert client.get(body["photo_url"]).headers["content-type"] == "image/webp"


def test_profile_marks_onboarding_complete(client, outbox):
    verified_user(client, outbox)
    client.put("/api/candidate/profile", json={"headline": "Hi"})
    assert client.get("/api/me").json()["onboarding_complete"] is True


def test_skills_deduplicated_case_insensitively(client, outbox):
    verified_user(client, outbox)
    payload = {**FULL_PROFILE, "skills": ["Python", "python", " PYTHON ", "C++", "C"]}
    body = client.put("/api/candidate/profile", json=payload).json()
    assert body["skills"] == ["Python", "C++", "C"]


def test_javascript_url_rejected(client, outbox):
    verified_user(client, outbox)
    bad = client.put("/api/candidate/profile", json={"portfolio_url": "javascript:alert(1)"})
    assert bad.status_code == 422


def test_linkedin_must_be_linkedin(client, outbox):
    verified_user(client, outbox)
    bad = client.put("/api/candidate/profile", json={"linkedin_url": "https://evil.com/in/x"})
    assert bad.status_code == 422
    spoof = client.put(
        "/api/candidate/profile", json={"linkedin_url": "https://linkedin.com.evil.com/in/x"}
    )
    assert spoof.status_code == 422


def test_invalid_country_rejected(client, outbox):
    verified_user(client, outbox)
    assert client.put("/api/candidate/profile", json={"country": "Germany"}).status_code == 422


def test_profile_update_does_not_wipe_unsent_fields(client, outbox):
    verified_user(client, outbox)
    client.put("/api/candidate/profile", json=FULL_PROFILE)
    client.put("/api/candidate/profile", json={"headline": "New headline"})
    body = client.get("/api/candidate/profile").json()
    assert body["headline"] == "New headline"
    assert body["city"] == "Berlin"


def test_fake_image_rejected(client, outbox):
    verified_user(client, outbox)
    files = {"file": ("x.jpg", b"<?php system($_GET['c']); ?>", "image/jpeg")}
    assert client.post("/api/candidate/profile/photo", files=files).status_code == 422


def test_oversized_image_rejected(client, outbox):
    verified_user(client, outbox)
    big = b"\x89PNG\r\n\x1a\n" + b"0" * (3 * 1024 * 1024)
    files = {"file": ("big.png", big, "image/png")}
    assert client.post("/api/candidate/profile/photo", files=files).status_code == 413


def test_media_key_traversal_rejected(client):
    assert client.get("/api/media/..%2F..%2Fetc%2Fpasswd").status_code == 404


def test_employer_only_user_forbidden(client, outbox):
    verified_user(client, outbox, role="employer")
    assert client.get("/api/candidate/profile").status_code == 403


def test_profile_fields_accept_null(client, outbox):
    verified_user(client, outbox)
    payload = {
        "headline": None,
        "summary": None,
        "city": None,
        "experience": [{"title": "Dev", "company": "A", "location": None, "description": None}],
    }
    response = client.put("/api/candidate/profile", json=payload)
    assert response.status_code == 200, response.text


def test_text_length_still_enforced(client, outbox):
    verified_user(client, outbox)
    assert client.put("/api/candidate/profile", json={"summary": "x" * 3001}).status_code == 422
    assert client.put("/api/candidate/profile", json={"headline": "x" * 201}).status_code == 422


def test_projects_round_trip_and_validation(client, outbox):
    verified_user(client, outbox)
    ok = client.put(
        "/api/candidate/profile",
        json={"projects": [{"name": "Orbit", "description": "Job search", "url": "https://x.dev"}]},
    )
    assert ok.status_code == 200 and ok.json()["projects"][0]["name"] == "Orbit"
    bad = client.put("/api/candidate/profile", json={"projects": [{"name": ""}]})
    assert bad.status_code == 422
    assert client.get("/api/candidate/profile").json()["projects"][0]["url"] == "https://x.dev"
