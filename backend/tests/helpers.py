import re
from urllib.parse import parse_qs, urlparse

from fastapi.testclient import TestClient

STRONG_PW = "violet-orbit-tamarind-42"


def prime_csrf(client: TestClient) -> None:
    token = client.get("/api/auth/csrf").json()["csrf_token"]
    client.headers["X-CSRF-Token"] = token


def register(
    client: TestClient,
    email: str = "jane@example.com",
    role: str = "candidate",
    password: str = STRONG_PW,
    full_name: str = "Jane Doe",
):
    prime_csrf(client)
    return client.post(
        "/api/auth/register",
        json={
            "email": email,
            "password": password,
            "full_name": full_name,
            "role": role,
            "locale": "en",
        },
    )


def token_from(mail) -> str:
    match = re.search(r"https?://\S+token=[\w\-]+", mail.text)
    assert match, mail.text
    return parse_qs(urlparse(match.group(0)).query)["token"][0]


def login(client: TestClient, email: str = "jane@example.com", password: str = STRONG_PW):
    prime_csrf(client)
    return client.post("/api/auth/login", json={"email": email, "password": password})


def verified_user(
    client: TestClient, outbox, email: str = "jane@example.com", role: str = "candidate"
) -> None:
    assert register(client, email=email, role=role).status_code == 201
    token = token_from(outbox.last(to=email))
    assert client.post("/api/auth/verify-email", json={"token": token}).status_code == 200
    assert login(client, email=email).status_code == 200


def admin_login(
    client: TestClient, db, email: str, password: str, role: str = "super_admin"
) -> str:
    """Create an administrator and sign in through the admin flow (password, then TOTP setup).
    Returns the TOTP secret. role="admin" makes a moderator without super-admin rights."""
    import pyotp

    from app.cli import create_admin
    from app.models import UserRole

    user = create_admin(db, email=email, full_name="Admin User", password=password)
    if role == "admin":
        for row in list(user.roles):
            if row.role.value == "super_admin":
                user.roles.remove(row)
                db.delete(row)
    db.flush()
    db.expire(user, ["roles"])
    _ = UserRole  # roles are loaded through the relationship
    prime_csrf(client)
    started = client.post("/api/admin/auth/login", json={"email": email, "password": password})
    assert started.status_code == 200, started.text
    secret = started.json()["secret"]
    done = client.post("/api/admin/auth/mfa/setup", json={"code": pyotp.TOTP(secret).now()})
    assert done.status_code == 200, done.text
    prime_csrf(client)
    return secret
