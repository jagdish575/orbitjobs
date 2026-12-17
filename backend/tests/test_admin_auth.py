import re

import pyotp
import pytest
from sqlalchemy import select

from app.cli import create_admin
from app.main import create_app
from app.models import AuditLog, Role, User, UserRole, UserSession
from tests.helpers import STRONG_PW, admin_login, login, prime_csrf, verified_user

PW = "obsidian-lantern-93"


def start(client, email="root@example.com", password=PW):
    prime_csrf(client)
    return client.post("/api/admin/auth/login", json={"email": email, "password": password})


def test_first_sign_in_enrols_totp_then_gives_an_admin_session(client, db):
    create_admin(db, email="root@example.com", full_name="Root", password=PW)
    db.flush()
    r = start(client)
    assert r.status_code == 200 and r.json()["mfa"] == "setup"
    secret = r.json()["secret"]
    assert r.json()["uri"].startswith("otpauth://totp/")
    assert client.get("/api/admin/agent").status_code == 401  # no session yet
    done = client.post("/api/admin/auth/mfa/setup", json={"code": pyotp.TOTP(secret).now()})
    assert done.status_code == 200
    session = db.scalar(select(UserSession).order_by(UserSession.created_at.desc()))
    assert session.is_admin_session is True
    me = client.get("/api/admin/me").json()
    assert me["email"] == "root@example.com" and "agent.control" in me["permissions"]
    user = db.scalar(select(User).where(User.email == "root@example.com"))
    assert user.mfa_enabled_at is not None and secret not in (user.mfa_secret or "")
    assert db.scalar(select(AuditLog).where(AuditLog.action == "admin.login"))


def test_enrolled_admin_needs_a_code(client, db):
    secret = admin_login(client, db, "root@example.com", PW)
    client.post("/api/auth/logout")
    r = start(client)
    assert r.json() == {"mfa": "required"}
    assert client.post("/api/admin/auth/mfa", json={"code": "000000"}).status_code == 400
    ok = client.post("/api/admin/auth/mfa", json={"code": pyotp.TOTP(secret).at(_later())})
    assert ok.status_code == 200


def _later():
    import time

    return time.time() + 30  # next step: a code just used in admin_login can't be replayed


def test_code_cannot_be_replayed(client, db):
    secret = admin_login(client, db, "root@example.com", PW)
    used = pyotp.TOTP(secret).now()
    client.post("/api/auth/logout")
    start(client)
    assert client.post("/api/admin/auth/mfa", json={"code": used}).status_code == 400


def test_five_wrong_codes_lock_the_step(client, db):
    admin_login(client, db, "root@example.com", PW)
    client.post("/api/auth/logout")
    start(client)
    for _ in range(5):
        client.post("/api/admin/auth/mfa", json={"code": "123456"})
    assert client.post("/api/admin/auth/mfa", json={"code": "123456"}).status_code == 429


def test_step_token_is_single_use(client, db):
    secret = admin_login(client, db, "root@example.com", PW)
    client.post("/api/auth/logout")
    start(client)
    client.post("/api/admin/auth/mfa", json={"code": pyotp.TOTP(secret).at(_later())})
    again = client.post("/api/admin/auth/mfa", json={"code": pyotp.TOTP(secret).at(_later() + 30)})
    assert again.status_code == 401


def test_non_admins_and_wrong_passwords_look_the_same(client, outbox, db):
    verified_user(client, outbox, email="cand@example.com")
    client.post("/api/auth/logout")
    create_admin(db, email="root@example.com", full_name="Root", password=PW)
    db.flush()
    a = start(client, "cand@example.com", STRONG_PW)
    b = start(client, "root@example.com", "wrong-password-xyz")
    c = start(client, "nobody@example.com", "whatever-123456")
    assert a.status_code == b.status_code == c.status_code == 401
    assert a.json() == b.json() == c.json()


def test_public_login_is_not_an_admin_session(client, db):
    create_admin(db, email="root@example.com", full_name="Root", password=PW)
    db.flush()
    login(client, email="root@example.com", password=PW)
    prime_csrf(client)
    # Included routers are not listed in app.routes on this FastAPI; the schema lists them all.
    paths = create_app().openapi()["paths"]
    admin_paths = sorted(
        p
        for p, ops in paths.items()
        if p.startswith("/api/admin/") and not p.startswith("/api/admin/auth") and "get" in ops
    )
    assert "/api/admin/me" in admin_paths and "/api/admin/agent" in admin_paths
    for path in admin_paths:
        concrete = re.sub(r"\{[a-z_]+\}", "00000000-0000-0000-0000-000000000000", path)
        r = client.get(concrete)
        assert r.status_code == 403 and r.json()["detail"]["code"] == "admin_session_required", path


def test_admin_role_cannot_control_the_agent(client, db):
    admin_login(client, db, "mod@example.com", PW, role="admin")
    assert client.get("/api/admin/agent").status_code == 403
    assert client.get("/api/admin/reports/daily").status_code == 200
    assert "agent.control" not in client.get("/api/admin/me").json()["permissions"]


def test_reset_mfa_cli(client, db):
    from app.cli import reset_mfa

    admin_login(client, db, "root@example.com", PW)
    reset_mfa(db, "root@example.com")
    db.flush()
    client.post("/api/auth/logout")
    assert start(client).json()["mfa"] == "setup"


@pytest.mark.parametrize("role", [Role.admin, Role.super_admin])
def test_permission_map(role):
    from app.core.permissions import PERMISSIONS

    assert "jobs.moderate" in PERMISSIONS[role.value]
    assert ("agent.control" in PERMISSIONS[role.value]) == (role == Role.super_admin)


def test_user_role_rows_unchanged_by_admin_flow(client, db):
    admin_login(client, db, "root@example.com", PW)
    user = db.scalar(select(User).where(User.email == "root@example.com"))
    roles = set(db.scalars(select(UserRole.role).where(UserRole.user_id == user.id)))
    assert {str(r) for r in roles} == {"admin", "super_admin"}
