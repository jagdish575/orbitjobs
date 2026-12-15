import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.core.csrf import CSRF_COOKIE, CSRF_HEADER, CSRFMiddleware
from app.core.ratelimit import RateLimiter
from app.core.security import (
    hash_password,
    hash_token,
    new_token,
    validate_password_strength,
    verify_password,
)


def test_password_hash_roundtrip():
    hashed = hash_password("correct horse battery")
    assert hashed != "correct horse battery"
    assert hashed.startswith("$argon2id$")
    assert verify_password("correct horse battery", hashed)
    assert not verify_password("wrong horse battery", hashed)


def test_verify_password_handles_garbage_hash():
    assert not verify_password("anything", "not-a-hash")


def test_new_token_returns_raw_and_hash():
    raw, hashed = new_token()
    assert raw != hashed
    assert len(hashed) == 64
    assert hash_token(raw) == hashed


@pytest.mark.parametrize("pw", ["short", "password123", "qwertyuiop", "jane.doe-2026!"])
def test_weak_passwords_rejected(pw):
    with pytest.raises(ValueError):
        validate_password_strength(pw, email="jane.doe@example.com")


def test_strong_password_accepted():
    validate_password_strength("violet-orbit-tamarind-42", email="jane@example.com")


def _csrf_app() -> TestClient:
    app = FastAPI()
    app.add_middleware(CSRFMiddleware, exempt_paths=set())

    @app.post("/thing")
    def thing():
        return {"ok": True}

    @app.get("/thing")
    def read():
        return {"ok": True}

    return TestClient(app)


def test_csrf_blocks_post_without_header():
    c = _csrf_app()
    assert c.get("/thing").status_code == 200
    c.cookies.set(CSRF_COOKIE, "abc")
    assert c.post("/thing").status_code == 403


def test_csrf_blocks_mismatched_header():
    c = _csrf_app()
    c.cookies.set(CSRF_COOKIE, "abc")
    assert c.post("/thing", headers={CSRF_HEADER: "xyz"}).status_code == 403


def test_csrf_allows_matching_header():
    c = _csrf_app()
    c.cookies.set(CSRF_COOKIE, "abc")
    assert c.post("/thing", headers={CSRF_HEADER: "abc"}).status_code == 200


def test_rate_limiter_blocks_after_limit(redis_client):
    limiter = RateLimiter(redis_client, "test:k", limit=5, window_s=60)
    assert all(limiter.hit() for _ in range(5))
    assert limiter.hit() is False
