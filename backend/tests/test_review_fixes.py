"""Regression tests for findings from the final branch review."""

import io
from pathlib import Path

import redis as redis_lib
from PIL import Image

from app.core.redis import get_redis
from tests.helpers import STRONG_PW, login, prime_csrf, register, verified_user

BACKEND = Path(__file__).resolve().parents[1]


# Critical 1: spoofable client IP / missing per-email register limit
def test_dockerfile_does_not_trust_every_proxy():
    dockerfile = (BACKEND / "Dockerfile").read_text()
    assert "forwarded-allow-ips=*" not in dockerfile.replace('"', "").replace(" ", "")


def test_register_limited_per_email_regardless_of_ip(client, outbox):
    codes = []
    for i in range(6):
        client.headers["X-Forwarded-For"] = f"203.0.113.{i}"
        codes.append(register(client, email="victim@example.com").status_code)
    assert codes[:3] == [201, 201, 201]
    assert len([m for m in outbox.messages if m.to == "victim@example.com"]) <= 3


# Important 1: NUL bytes must not reach PostgreSQL
def test_nul_in_query_is_rejected_not_500(client):
    assert client.get("/api/jobs", params={"q": "a\x00b"}).status_code == 422
    assert client.get("/api/companies", params={"q": "\x00"}).status_code == 422


def test_nul_in_json_body_is_rejected_not_500(client):
    prime_csrf(client)
    response = client.post(
        "/api/auth/register",
        json={
            "email": "nul@example.com",
            "password": STRONG_PW,
            "full_name": "Ja\x00ne",
            "role": "candidate",
            "locale": "en",
        },
    )
    assert response.status_code == 422


# Important 2: registration timing must not depend on whether the account exists
def test_register_hashes_password_even_for_existing_email(client, outbox, monkeypatch):
    register(client)
    calls = []
    import app.services.auth as auth_service

    real = auth_service.hash_password
    monkeypatch.setattr(auth_service, "hash_password", lambda pw: calls.append(pw) or real(pw))
    register(client)
    assert calls, "existing-email path skipped the password hash (timing oracle)"


# Important 3: lockout must count attempts before checking, and fail closed without Redis
def test_attempts_counted_before_password_check(client, redis_client):
    register(client)
    redis_client.set("rl:login-fail:jane@example.com", 5, ex=900)
    assert login(client).status_code == 429


def test_success_after_few_failures_resets_counter(client, redis_client):
    register(client)
    for _ in range(3):
        login(client, password="not-the-password-99")
    assert login(client).status_code == 200
    assert redis_client.get("rl:login-fail:jane@example.com") in (None, "0")


def test_login_fails_closed_when_redis_is_down(app, client):
    register(client)
    dead = redis_lib.Redis(host="127.0.0.1", port=1, socket_connect_timeout=0.2)
    app.dependency_overrides[get_redis] = lambda: dead
    assert login(client).status_code == 503


# Important 4: lockout must look identical for real and unknown emails, including after expiry
def test_lockout_expiry_identical_for_known_and_unknown(client, redis_client):
    register(client)
    for email in ("jane@example.com", "ghost@example.com"):
        for _ in range(5):
            login(client, email=email, password="not-the-password-99")
    redis_client.flushdb()  # window expired
    known = login(client, email="jane@example.com", password="not-the-password-99")
    unknown = login(client, email="ghost@example.com", password="not-the-password-99")
    assert known.status_code == unknown.status_code == 401


# Important 5: decompression bombs
def test_huge_dimension_image_rejected(client, outbox):
    verified_user(client, outbox)
    buf = io.BytesIO()
    Image.new("1", (6000, 5000)).save(buf, "PNG", optimize=True)
    assert len(buf.getvalue()) < 2 * 1024 * 1024
    files = {"file": ("big.png", buf.getvalue(), "image/png")}
    assert client.post("/api/candidate/profile/photo", files=files).status_code == 422


# Important 6: deleting an account removes the photo file
def test_account_deletion_removes_photo(client, outbox):
    verified_user(client, outbox)
    buf = io.BytesIO()
    Image.new("RGB", (32, 32)).save(buf, "PNG")
    url = client.post(
        "/api/candidate/profile/photo", files={"file": ("a.png", buf.getvalue(), "image/png")}
    ).json()["photo_url"]
    assert client.get(url).status_code == 200
    assert client.request("DELETE", "/api/me", json={"password": STRONG_PW}).status_code == 204
    assert client.get(url).status_code == 404
