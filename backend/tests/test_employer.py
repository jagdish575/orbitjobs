import io

from PIL import Image

from app.services.company import email_domain_matches
from tests.helpers import verified_user

ACME = {
    "company_name": "Acme Robotics",
    "company_email": "talent@acme.io",
    "company_website": "https://www.acme.io",
    "industry": "Robotics",
    "country": "US",
    "city": "Austin",
    "recruiter_name": "Ravi Kumar",
    "recruiter_title": "Talent Lead",
    "description": "We build warehouse robots.",
}


def test_employer_profile_created_pending(client, outbox):
    verified_user(client, outbox, email="ravi@acme.io", role="employer")
    response = client.put("/api/employer/profile", json=ACME)
    assert response.status_code == 200
    body = response.json()
    assert body["company"]["slug"] == "acme-robotics"
    assert body["company"]["verification_status"] == "pending"
    assert body["email_domain_matches"] is True
    assert client.get("/api/me").json()["onboarding_complete"] is True


def test_employer_cannot_self_verify(client, outbox):
    verified_user(client, outbox, email="ravi@acme.io", role="employer")
    response = client.put("/api/employer/profile", json={**ACME, "verification_status": "verified"})
    assert response.status_code == 422
    client.put("/api/employer/profile", json=ACME)
    assert client.get("/api/employer/profile").json()["company"]["verification_status"] == "pending"


def test_company_slug_clash_gets_suffix(client, outbox, app):
    verified_user(client, outbox, email="ravi@acme.io", role="employer")
    client.put("/api/employer/profile", json=ACME)
    client.post("/api/auth/logout")
    verified_user(client, outbox, email="lee@acme-two.io", role="employer")
    other = {**ACME, "company_email": "lee@acme-two.io", "company_website": "https://acme-two.io"}
    body = client.put("/api/employer/profile", json=other).json()
    assert body["company"]["slug"] == "acme-robotics-2"


def test_profile_update_keeps_company_and_slug(client, outbox):
    verified_user(client, outbox, email="ravi@acme.io", role="employer")
    client.put("/api/employer/profile", json=ACME)
    renamed = client.put("/api/employer/profile", json={**ACME, "city": "Dallas"}).json()
    assert renamed["company"]["slug"] == "acme-robotics"
    assert renamed["company"]["city"] == "Dallas"


def test_get_profile_before_creation_is_404(client, outbox):
    verified_user(client, outbox, email="ravi@acme.io", role="employer")
    assert client.get("/api/employer/profile").status_code == 404


def test_candidate_only_user_forbidden(client, outbox):
    verified_user(client, outbox)
    assert client.put("/api/employer/profile", json=ACME).status_code == 403


def test_company_website_must_be_http(client, outbox):
    verified_user(client, outbox, email="ravi@acme.io", role="employer")
    bad = {**ACME, "company_website": "ftp://acme.io"}
    assert client.put("/api/employer/profile", json=bad).status_code == 422


def test_logo_upload(client, outbox):
    verified_user(client, outbox, email="ravi@acme.io", role="employer")
    client.put("/api/employer/profile", json=ACME)
    buf = io.BytesIO()
    Image.new("RGB", (40, 40), (11, 21, 48)).save(buf, "JPEG")
    files = {"file": ("logo.jpg", buf.getvalue(), "image/jpeg")}
    response = client.post("/api/employer/company/logo", files=files)
    assert response.status_code == 200
    assert response.json()["company"]["logo_url"].startswith("/api/media/")


def test_non_latin_company_name_gets_slug(client, outbox):
    verified_user(client, outbox, email="ravi@acme.io", role="employer")
    payload = {**ACME, "company_name": "株式会社テスト"}
    body = client.put("/api/employer/profile", json=payload).json()
    assert body["company"]["slug"]
    assert body["company"]["name"] == "株式会社テスト"


def test_email_domain_match_rules():
    assert email_domain_matches("a@acme.io", "https://www.acme.io")
    assert email_domain_matches("a@hr.acme.io", "https://acme.io")
    assert not email_domain_matches("a@gmail.com", "https://acme.io")
    assert not email_domain_matches("a@notacme.io", "https://acme.io")
    assert not email_domain_matches("a@acme.io", None)


def test_optional_fields_accept_null(client, outbox):
    verified_user(client, outbox, email="ravi@acme.io", role="employer")
    payload = {
        **ACME,
        "industry": None,
        "city": None,
        "description": None,
        "recruiter_title": None,
        "company_website": None,
        "country": None,
    }
    response = client.put("/api/employer/profile", json=payload)
    assert response.status_code == 200, response.text
