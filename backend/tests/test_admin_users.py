"""Admin user and company management. Nobody acts on themselves; super admins are untouchable
from the console; admin rights are granted only by super admins."""

import pytest
from sqlalchemy import func, select

from app.models import (
    AuditLog,
    Company,
    Job,
    JobStatus,
    Role,
    User,
    UserRole,
    UserSession,
    UserStatus,
    VerificationStatus,
)
from app.services.employer_jobs import get_apply_fetch
from tests.factories import make_job
from tests.helpers import STRONG_PW, admin_login, login, verified_user
from tests.test_employer_jobs import FakeFetch

PW = "obsidian-lantern-93"


def audit_rows(db, action):
    return db.scalars(select(AuditLog).where(AuditLog.action == action)).all()


def user(db, email="jane@example.com", roles=("candidate",)) -> User:
    from app.core.security import hash_password
    from app.services.auth import now

    u = User(
        email=email,
        full_name="Jane Doe",
        password_hash=hash_password(STRONG_PW),
        email_verified_at=now(),
    )
    db.add(u)
    db.flush()
    for r in roles:
        db.add(UserRole(user_id=u.id, role=Role(r)))
    db.flush()
    db.refresh(u)
    return u


@pytest.fixture
def mod(client, db, app):
    app.dependency_overrides[get_apply_fetch] = FakeFetch
    admin_login(client, db, "mod@example.com", PW, role="admin")
    return client


@pytest.fixture
def root(client, db, app):
    app.dependency_overrides[get_apply_fetch] = FakeFetch
    admin_login(client, db, "root@example.com", PW)
    return client


def test_list_and_view_user_is_audited(mod, db):
    u = user(db)
    listing = mod.get("/api/admin/users", params={"q": "jane"}).json()
    assert [i["email"] for i in listing["items"]] == ["jane@example.com"]
    assert mod.get("/api/admin/users", params={"role": "admin"}).json()["total"] == 1
    assert mod.get("/api/admin/users", params={"status": "bogus"}).status_code == 422
    assert audit_rows(db, "user.view") == []
    detail = mod.get(f"/api/admin/users/{u.id}").json()
    assert detail["user"]["email"] == "jane@example.com" and "audit" in detail
    assert "password_hash" not in str(detail) and "mfa_secret" not in str(detail)
    assert len(audit_rows(db, "user.view")) == 1


def test_suspend_revokes_sessions_and_blocks_login(mod, db, app):
    from fastapi.testclient import TestClient

    u = user(db)
    with TestClient(app, base_url="http://testserver") as other:
        assert login(other, email="jane@example.com").status_code == 200
        assert mod.post(f"/api/admin/users/{u.id}/suspend", json={}).status_code == 422
        r = mod.post(f"/api/admin/users/{u.id}/suspend", json={"reason": "Spam postings"})
        assert r.status_code == 200 and r.json()["status"] == "suspended"
        open_sessions = db.scalar(
            select(func.count())
            .select_from(UserSession)
            .where(UserSession.user_id == u.id, UserSession.revoked_at.is_(None))
        )
        assert open_sessions == 0
        assert other.get("/api/me").status_code == 401
        assert login(other, email="jane@example.com").status_code == 403
        assert mod.post(f"/api/admin/users/{u.id}/reactivate").json()["status"] == "active"
        assert login(other, email="jane@example.com").status_code == 200
    row = audit_rows(db, "user.suspend")[0]
    assert row.details["reason"] == "Spam postings" and row.target_id == str(u.id)


def test_verify_email(mod, db):
    u = user(db)
    u.email_verified_at = None
    db.flush()
    assert mod.post(f"/api/admin/users/{u.id}/verify-email").json()["email_verified"] is True


def test_nobody_acts_on_themselves(root, db):
    me = db.scalar(select(User).where(User.email == "root@example.com"))
    for action in ("suspend", "delete"):
        r = root.post(f"/api/admin/users/{me.id}/{action}", json={"reason": "testing it"})
        assert r.status_code == 403 and r.json()["detail"]["code"] == "self_action", action
    assert root.post(f"/api/admin/users/{me.id}/revoke-admin").status_code == 403


def test_super_admins_are_protected(root, db):
    other = user(db, email="boss@example.com", roles=("admin", "super_admin"))
    for action in ("suspend", "delete"):
        r = root.post(f"/api/admin/users/{other.id}/{action}", json={"reason": "testing it"})
        assert r.status_code == 403 and r.json()["detail"]["code"] == "protected_account"
    for action in ("revoke-admin", "reset-mfa", "reactivate"):
        assert root.post(f"/api/admin/users/{other.id}/{action}").status_code == 403, action


def test_admin_role_cannot_grant_or_act_on_admins(mod, db):
    u = user(db)
    colleague = user(db, email="peer@example.com", roles=("admin",))
    assert mod.post(f"/api/admin/users/{u.id}/grant-admin").status_code == 403
    r = mod.post(f"/api/admin/users/{colleague.id}/suspend", json={"reason": "testing it"})
    assert r.status_code == 403


def test_super_admin_grants_revokes_and_resets(root, db):
    u = user(db)
    r = root.post(f"/api/admin/users/{u.id}/grant-admin")
    assert r.status_code == 200 and "admin" in r.json()["roles"]
    u.mfa_secret, u.mfa_enabled_at = "x", None
    db.flush()
    assert root.post(f"/api/admin/users/{u.id}/reset-mfa").status_code == 200
    db.refresh(u)
    assert u.mfa_secret is None
    r = root.post(f"/api/admin/users/{u.id}/revoke-admin")
    assert r.status_code == 200 and "admin" not in r.json()["roles"]
    assert root.post(f"/api/admin/users/{u.id}/reset-mfa").status_code == 409  # not an admin
    assert [len(audit_rows(db, a)) for a in ("admin.grant", "admin.revoke", "admin.mfa_reset")] == [
        1,
        1,
        1,
    ]


def test_delete_uses_delete_account_and_audits_reason(mod, db):
    u = user(db)
    assert mod.post(f"/api/admin/users/{u.id}/delete", json={}).status_code == 422
    r = mod.post(f"/api/admin/users/{u.id}/delete", json={"reason": "Requested by email"})
    assert r.status_code == 200
    db.refresh(u)
    assert u.status == UserStatus.deleted and u.email.startswith("deleted+")
    row = audit_rows(db, "user.delete")[0]
    assert row.details["reason"] == "Requested by email"
    assert mod.post(f"/api/admin/users/{u.id}/delete", json={"reason": "again"}).status_code == 409


def test_deleting_the_last_owner_hands_the_company_on(mod, client, outbox, db):
    owner = user(db, email="ravi@acme.io", roles=("employer",))
    recruiter = user(db, email="mia@acme.io", roles=("employer",))
    from app.models import EmployerProfile

    company = Company(slug="acme", name="Acme", verification_status=VerificationStatus.verified)
    db.add(company)
    db.flush()
    for u, is_owner in ((owner, True), (recruiter, False)):
        db.add(
            EmployerProfile(
                user_id=u.id,
                company_id=company.id,
                recruiter_name=u.full_name,
                company_email=u.email,
                is_owner=is_owner,
            )
        )
    db.flush()
    mod.post(f"/api/admin/users/{owner.id}/delete", json={"reason": "Left the company"})
    db.expire_all()
    assert db.get(EmployerProfile, recruiter.id).is_owner is True


def test_company_create_list_patch_and_detail(mod, db):
    r = mod.post(
        "/api/admin/companies",
        json={"name": "Initech", "website": "https://initech.example", "country": "US"},
    )
    assert r.status_code == 201
    company_id = r.json()["id"]
    assert r.json()["verification_status"] == "unverified"
    assert mod.get("/api/admin/companies", params={"q": "initech"}).json()["total"] == 1
    patched = mod.patch(f"/api/admin/companies/{company_id}", json={"industry": "Software"})
    assert patched.json()["industry"] == "Software"
    detail = mod.get(f"/api/admin/companies/{company_id}").json()
    assert {"company", "vacancies", "sources", "team"} <= set(detail)
    assert mod.patch(f"/api/admin/companies/{company_id}", json={"slug": "x"}).status_code == 422
    assert len(audit_rows(db, "company.create")) == 1 and len(audit_rows(db, "company.update")) == 1


def test_company_rejected_sends_its_jobs_to_review(mod, db):
    company = Company(slug="acme", name="Acme", verification_status=VerificationStatus.verified)
    db.add(company)
    db.flush()
    live = make_job(db, company, origin="employer")
    found = make_job(db, company)  # discovered: not the employer's to lose
    r = mod.patch(f"/api/admin/companies/{company.id}", json={"verification_status": "rejected"})
    assert r.status_code == 200 and r.json()["verification_status"] == "rejected"
    db.refresh(live)
    db.refresh(found)
    assert live.status == JobStatus.needs_review and live.review_reason == "employer_unverified"
    assert found.status == JobStatus.active
    assert db.get(Job, live.id).company_id == company.id


def test_candidates_cannot_reach_user_admin(client, outbox, db):
    verified_user(client, outbox)
    assert client.get("/api/admin/users").status_code == 403
    assert client.get("/api/admin/companies").status_code == 403
