"""Company team: owners invite recruiters by email; recruiters manage jobs, owners the company."""

import re
from datetime import UTC, datetime, timedelta

from sqlalchemy import select

from app.models import Company, EmployerProfile, RecruiterInvite, User, VerificationStatus
from app.services.employer_jobs import get_apply_fetch
from tests.helpers import login, prime_csrf, verified_user
from tests.test_employer import ACME
from tests.test_employer_jobs import JOB, FakeFetch

GLOBEX = {
    **ACME,
    "company_name": "Globex",
    "company_email": "hr@globex.io",
    "company_website": "https://globex.io",
}


def owner(client, outbox, db, email="ravi@acme.io", company=ACME):
    verified_user(client, outbox, email=email, role="employer")
    client.put("/api/employer/profile", json=company)
    prime_csrf(client)
    return db.scalar(select(EmployerProfile).join(User).where(User.email == email))


def invite(client, outbox, email="mia@example.com"):
    r = client.post("/api/employer/team/invites", json={"email": email})
    assert r.status_code == 201, r.text
    mail = outbox.last(to=email)
    token = re.search(r"token=([\w-]+)", mail.text).group(1)
    return r.json(), token, mail


def switch_to(client, outbox, email, role="candidate"):
    client.post("/api/auth/logout")
    verified_user(client, outbox, email=email, role=role)
    prime_csrf(client)


def test_owner_invites_and_recruiter_joins(client, outbox, db):
    profile = owner(client, outbox, db)
    assert profile.is_owner
    body, token, mail = invite(client, outbox)
    assert "Acme Robotics" in mail.subject
    assert "/en/team/accept?token=" in mail.text and "/employer/team/accept" not in mail.text
    assert [i["email"] for i in client.get("/api/employer/team").json()["invites"]] == [
        "mia@example.com"
    ]

    switch_to(client, outbox, "mia@example.com")
    r = client.post("/api/employer/team/accept", json={"token": token})
    assert r.status_code == 200, r.text
    me = client.get("/api/me").json()
    assert "employer" in me["roles"]
    joined = db.scalar(select(EmployerProfile).join(User).where(User.email == "mia@example.com"))
    assert joined.company_id == profile.company_id and not joined.is_owner
    assert joined.company_email == "mia@example.com"
    team = client.get("/api/employer/team").json()
    assert sorted(m["email"] for m in team["members"]) == ["mia@example.com", "ravi@acme.io"]
    assert team["invites"] == []
    # The invite works once.
    assert client.post("/api/employer/team/accept", json={"token": token}).status_code == 400


def test_accept_with_another_email_is_refused(client, outbox, db):
    owner(client, outbox, db)
    _, token, _ = invite(client, outbox)
    switch_to(client, outbox, "someone@example.com")
    r = client.post("/api/employer/team/accept", json={"token": token})
    assert r.status_code == 403 and r.json()["detail"]["code"] == "invite_email_mismatch"


def test_member_of_another_company_cannot_accept(client, outbox, db):
    owner(client, outbox, db)
    _, token, _ = invite(client, outbox, email="boss@globex.io")
    client.post("/api/auth/logout")
    owner(client, outbox, db, email="boss@globex.io", company=GLOBEX)
    r = client.post("/api/employer/team/accept", json={"token": token})
    assert r.status_code == 409 and r.json()["detail"]["code"] == "already_in_company"


def test_expired_or_revoked_invites_fail(client, outbox, db):
    owner(client, outbox, db)
    first, token_a, _ = invite(client, outbox, email="mia@example.com")
    assert client.delete(f"/api/employer/team/invites/{first['id']}").status_code == 204
    _, token_b, _ = invite(client, outbox, email="leo@example.com")
    row = db.scalar(select(RecruiterInvite).where(RecruiterInvite.email == "leo@example.com"))
    row.expires_at = datetime.now(UTC) - timedelta(minutes=1)
    db.flush()
    switch_to(client, outbox, "mia@example.com")
    assert client.post("/api/employer/team/accept", json={"token": token_a}).status_code == 400
    switch_to(client, outbox, "leo@example.com")
    assert client.post("/api/employer/team/accept", json={"token": token_b}).status_code == 400
    assert client.post("/api/employer/team/accept", json={"token": "nope"}).status_code == 400


def test_invite_needs_a_valid_email_and_caps_pending(client, outbox, db):
    owner(client, outbox, db)
    assert client.post("/api/employer/team/invites", json={"email": "nope"}).status_code == 422
    for n in range(20):
        assert (
            client.post(
                "/api/employer/team/invites", json={"email": f"p{n}@example.com"}
            ).status_code
            == 201
        )
    r = client.post("/api/employer/team/invites", json={"email": "p20@example.com"})
    assert r.status_code == 409 and r.json()["detail"]["code"] == "too_many_invites"


def test_recruiter_manages_jobs_not_the_company(client, outbox, db, app):
    profile = owner(client, outbox, db)
    db.get(Company, profile.company_id).verification_status = VerificationStatus.verified
    db.flush()
    app.dependency_overrides[get_apply_fetch] = FakeFetch
    _, token, _ = invite(client, outbox)
    switch_to(client, outbox, "mia@example.com")
    client.post("/api/employer/team/accept", json={"token": token})
    prime_csrf(client)

    job = client.post("/api/employer/jobs", json=JOB)
    assert job.status_code == 201 and job.json()["status"] == "active"
    r = client.put("/api/employer/profile", json={**ACME, "description": "Changed by recruiter"})
    assert r.status_code == 403 and r.json()["detail"]["code"] == "owner_only"
    mine = {**ACME, "recruiter_name": "Mia Lopez", "company_email": "mia@example.com"}
    assert client.put("/api/employer/profile", json=mine).status_code == 200
    invite_r = client.post("/api/employer/team/invites", json={"email": "x@example.com"})
    assert invite_r.status_code == 403
    # The owner sees the recruiter's job.
    client.post("/api/auth/logout")
    login(client, email="ravi@acme.io")
    prime_csrf(client)
    assert client.get(f"/api/employer/jobs/{job.json()['id']}").status_code == 200


def test_owners_cannot_remove_the_last_owner(client, outbox, db):
    profile = owner(client, outbox, db)
    r = client.delete(f"/api/employer/team/{profile.user_id}")
    assert r.status_code == 409 and r.json()["detail"]["code"] == "last_owner"


def test_owner_promotes_and_removes_members(client, outbox, db):
    profile = owner(client, outbox, db)
    _, token, _ = invite(client, outbox)
    switch_to(client, outbox, "mia@example.com")
    client.post("/api/employer/team/accept", json={"token": token})
    mia = db.scalar(select(User).where(User.email == "mia@example.com"))
    client.post("/api/auth/logout")
    login(client, email="ravi@acme.io")
    prime_csrf(client)

    assert client.post(f"/api/employer/team/{mia.id}/owner").status_code == 200
    # With a second owner, the first may leave.
    assert client.delete(f"/api/employer/team/{profile.user_id}").status_code == 204
    db.expire_all()
    assert db.get(EmployerProfile, profile.user_id) is None
    ravi = db.get(User, profile.user_id)
    assert "employer" not in ravi.role_names


def test_owner_removes_a_recruiter(client, outbox, db):
    owner(client, outbox, db)
    _, token, _ = invite(client, outbox)
    switch_to(client, outbox, "mia@example.com")
    client.post("/api/employer/team/accept", json={"token": token})
    mia = db.scalar(select(User).where(User.email == "mia@example.com"))
    client.post("/api/auth/logout")
    login(client, email="ravi@acme.io")
    prime_csrf(client)
    assert client.delete(f"/api/employer/team/{mia.id}").status_code == 204
    db.expire_all()
    assert db.get(EmployerProfile, mia.id) is None
    assert "employer" not in db.get(User, mia.id).role_names


def test_another_companys_team_is_not_found(client, outbox, db):
    acme = owner(client, outbox, db)
    first, _, _ = invite(client, outbox)
    client.post("/api/auth/logout")
    owner(client, outbox, db, email="boss@globex.io", company=GLOBEX)
    assert client.delete(f"/api/employer/team/{acme.user_id}").status_code == 404
    assert client.post(f"/api/employer/team/{acme.user_id}/owner").status_code == 404
    assert client.delete(f"/api/employer/team/invites/{first['id']}").status_code == 404
    team = client.get("/api/employer/team").json()
    assert [m["email"] for m in team["members"]] == ["boss@globex.io"] and team["invites"] == []
