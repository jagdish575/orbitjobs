from datetime import UTC, datetime, timedelta

from sqlalchemy import select, update

from app.models import AuthToken, TokenPurpose, User
from tests.helpers import STRONG_PW, login, prime_csrf, register, token_from, verified_user


def test_csrf_endpoint_sets_cookie(client):
    response = client.get("/api/auth/csrf")
    assert response.status_code == 200
    assert client.cookies.get("jo_csrf") == response.json()["csrf_token"]


def test_register_requires_csrf(client):
    response = client.post(
        "/api/auth/register",
        json={
            "email": "a@b.io",
            "password": STRONG_PW,
            "full_name": "A",
            "role": "candidate",
            "locale": "en",
        },
    )
    assert response.status_code == 403


def test_register_sends_verification_email(client, outbox):
    response = register(client)
    assert response.status_code == 201
    assert response.json() == {"status": "verification_sent"}
    mail = outbox.last(to="jane@example.com")
    assert "/en/verify-email?token=" in mail.text


def test_register_rejects_weak_password(client):
    response = register(client, password="password123")
    assert response.status_code == 422


def test_register_rejects_admin_role(client):
    prime_csrf(client)
    response = client.post(
        "/api/auth/register",
        json={
            "email": "x@y.io",
            "password": STRONG_PW,
            "full_name": "X",
            "role": "admin",
            "locale": "en",
        },
    )
    assert response.status_code == 422


def test_duplicate_registration_is_indistinguishable(client, outbox, db):
    first = register(client, email="Foo@Example.com ")
    second = register(client, email="foo@example.com")
    assert first.status_code == second.status_code == 201
    assert first.json() == second.json()
    assert db.scalar(select(User).where(User.email == "foo@example.com")) is not None
    assert len(db.scalars(select(User)).all()) == 1
    assert outbox.last(to="foo@example.com").subject == "You already have a JobOrbit AI account"


def test_verify_then_login_sets_session(client, outbox):
    verified_user(client, outbox)
    assert client.cookies.get("jo_session")
    me = client.get("/api/me").json()
    assert me["email"] == "jane@example.com"
    assert me["email_verified"] is True
    assert me["roles"] == ["candidate"]
    assert me["onboarding_complete"] is False


def test_unverified_user_can_login_but_is_flagged(client):
    register(client)
    assert login(client).status_code == 200
    assert client.get("/api/me").json()["email_verified"] is False


def test_wrong_password_and_unknown_email_look_identical(client):
    register(client)
    wrong = login(client, password="not-the-password-99")
    unknown = login(client, email="nobody@example.com")
    assert wrong.status_code == unknown.status_code == 401
    assert wrong.json() == unknown.json()


def test_account_locks_after_five_failures(client):
    register(client)
    for _ in range(5):
        assert login(client, password="not-the-password-99").status_code == 401
    assert login(client).status_code == 429


def test_unknown_email_also_rate_limited(client):
    for _ in range(5):
        login(client, email="ghost@example.com", password="whatever-pass-1")
    assert login(client, email="ghost@example.com", password="whatever-pass-1").status_code == 429


def test_logout_revokes_session(client, outbox):
    verified_user(client, outbox)
    assert client.post("/api/auth/logout").status_code == 204
    assert client.get("/api/me").status_code == 401


def test_me_requires_auth(client):
    assert client.get("/api/me").status_code == 401


def test_forgot_password_always_accepted(client, outbox):
    prime_csrf(client)
    response = client.post("/api/auth/forgot-password", json={"email": "nobody@example.com"})
    assert response.status_code == 202
    assert outbox.messages == []


def test_reset_token_single_use_and_revokes_sessions(client, outbox, app):
    verified_user(client, outbox)
    old_session = client.cookies.get("jo_session")
    client.post("/api/auth/forgot-password", json={"email": "jane@example.com"})
    token = token_from(outbox.last(to="jane@example.com"))
    new_pw = "lilac-comet-harbour-77"
    first = client.post("/api/auth/reset-password", json={"token": token, "password": new_pw})
    assert first.status_code == 200
    second = client.post("/api/auth/reset-password", json={"token": token, "password": new_pw})
    assert second.status_code == 400
    client.cookies.set("jo_session", old_session)
    assert client.get("/api/me").status_code == 401
    assert login(client, password=new_pw).status_code == 200


def test_expired_reset_token_rejected(client, outbox, db):
    verified_user(client, outbox)
    client.post("/api/auth/forgot-password", json={"email": "jane@example.com"})
    token = token_from(outbox.last(to="jane@example.com"))
    db.execute(
        update(AuthToken)
        .where(AuthToken.purpose == TokenPurpose.reset_password)
        .values(expires_at=datetime.now(UTC) - timedelta(minutes=1))
    )
    response = client.post(
        "/api/auth/reset-password", json={"token": token, "password": "lilac-comet-harbour-77"}
    )
    assert response.status_code == 400


def test_expired_verify_token_rejected(client, outbox, db):
    register(client)
    token = token_from(outbox.last(to="jane@example.com"))
    db.execute(update(AuthToken).values(expires_at=datetime.now(UTC) - timedelta(seconds=1)))
    assert client.post("/api/auth/verify-email", json={"token": token}).status_code == 400


def test_verify_token_expiry_is_48_hours(client, outbox, db):
    register(client)
    row = db.scalar(select(AuthToken).where(AuthToken.purpose == TokenPurpose.verify_email))
    delta = row.expires_at - row.created_at
    assert timedelta(hours=47) < delta <= timedelta(hours=48, minutes=1)


def test_delete_account_requires_password_and_anonymises(client, outbox, db):
    verified_user(client, outbox)
    bad = client.request("DELETE", "/api/me", json={"password": "nope-nope-nope-1"})
    assert bad.status_code == 403
    assert client.request("DELETE", "/api/me", json={"password": STRONG_PW}).status_code == 204
    assert login(client).status_code == 401
    user = db.scalar(select(User).where(User.email.like("deleted+%")))
    assert user is not None and user.full_name == "Deleted user"


def test_resend_verification_limited(client, outbox):
    register(client)
    login(client)
    codes = [client.post("/api/auth/resend-verification").status_code for _ in range(4)]
    assert codes == [202, 202, 202, 429]
