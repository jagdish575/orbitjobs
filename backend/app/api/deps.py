import ipaddress
from collections.abc import Callable

import redis
from fastapi import Depends, HTTPException, Request
from sqlalchemy.orm import Session

from app.core.db import get_db
from app.core.ratelimit import RateLimiter
from app.core.redis import get_redis
from app.models import User
from app.services.auth import resolve_session

SESSION_COOKIE = "jo_session"


def client_ip(request: Request) -> str | None:
    """The peer address as a valid IP string, or None. Proxy headers are resolved by uvicorn."""
    host = request.client.host if request.client else None
    try:
        return str(ipaddress.ip_address(host)) if host else None
    except ValueError:
        return None


def optional_user(request: Request, db: Session = Depends(get_db)) -> User | None:
    return resolve_session(db, request.cookies.get(SESSION_COOKIE))


def current_user(user: User | None = Depends(optional_user)) -> User:
    if user is None:
        raise HTTPException(401, detail={"code": "unauthenticated",
                                         "message": "Sign in to continue."})
    return user


def require_verified(user: User = Depends(current_user)) -> User:
    if user.email_verified_at is None:
        raise HTTPException(403, detail={"code": "email_unverified",
                                         "message": "Verify your email address first."})
    return user


def require_roles(*roles: str) -> Callable[..., User]:
    def dependency(user: User = Depends(require_verified)) -> User:
        if not user.role_names & set(roles):
            raise HTTPException(403, detail={"code": "forbidden",
                                             "message": "You do not have access to this."})
        return user

    return dependency


def rate_limit(key: str, limit: int, window_s: int) -> Callable[..., None]:
    """Per-IP limiter as a dependency."""

    def dependency(request: Request, r: redis.Redis = Depends(get_redis)) -> None:
        if not RateLimiter(r, f"{key}:{client_ip(request) or 'unknown'}", limit, window_s).hit():
            raise HTTPException(429, detail={"code": "rate_limited",
                                             "message": "Too many requests. Try again later."})

    return dependency
