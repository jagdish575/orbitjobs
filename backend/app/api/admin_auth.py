"""Separate admin sign-in: password, then a TOTP code (set up on first sign-in). Only this flow
creates admin sessions; a session from the public login never reaches the admin API."""

import json
import secrets
from datetime import UTC, datetime

import redis
from fastapi import APIRouter, Depends, HTTPException, Request, Response
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy.orm import Session

from app.api.auth import (
    GENERIC_LOGIN_ERROR,
    LOGIN_MAX_FAILURES,
    LOGIN_WINDOW_S,
    TOO_MANY,
    UNAVAILABLE,
    _set_session_cookie,
)
from app.api.deps import SESSION_COOKIE, client_ip, rate_limit, require_admin_session
from app.core import mfa
from app.core.config import get_settings
from app.core.db import get_db
from app.core.permissions import permissions_for
from app.core.redis import get_redis
from app.core.security import hash_token
from app.models import User
from app.schemas.auth import LoginIn
from app.services import auth as svc
from app.services.audit import audit

router = APIRouter(prefix="/admin", tags=["admin-auth"])
STEP_COOKIE = "jo_admin_step"
STEP_TTL_S = 300
CODE_ATTEMPTS = 5
CODE_WINDOW_S = 600
BAD_CODE = {"code": "invalid_code", "message": "That code is not valid. Try the current one."}
NO_STEP = {"code": "sign_in_expired", "message": "Start the sign-in again."}


class CodeIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    code: str = Field(min_length=6, max_length=6, pattern=r"^\d{6}$")


def _step_key(raw: str) -> str:
    return f"admin-step:{hash_token(raw)}"


def _set_step(response: Response, r: redis.Redis, payload: dict) -> None:
    raw = secrets.token_urlsafe(32)
    r.set(_step_key(raw), json.dumps(payload), ex=STEP_TTL_S)
    response.set_cookie(
        STEP_COOKIE,
        raw,
        max_age=STEP_TTL_S,
        httponly=True,
        samesite="strict",
        secure=get_settings().secure_cookies,
        path="/api/admin/auth",
    )


def _take_step(request: Request, r: redis.Redis) -> tuple[str, dict]:
    raw = request.cookies.get(STEP_COOKIE)
    data = r.get(_step_key(raw)) if raw else None
    if not data:
        raise HTTPException(401, detail=NO_STEP)
    return raw, json.loads(data)


@router.post("/auth/login", dependencies=[Depends(rate_limit("admin-login-ip", 20, 900))])
def admin_login(
    body: LoginIn,
    response: Response,
    db: Session = Depends(get_db),
    r: redis.Redis = Depends(get_redis),
) -> dict:
    attempts_key = f"rl:login-fail:{body.email}"
    try:
        pipe = r.pipeline()
        pipe.incr(attempts_key)
        pipe.expire(attempts_key, LOGIN_WINDOW_S, nx=True)
        attempts, _ = pipe.execute()
    except redis.RedisError:
        raise HTTPException(503, detail=UNAVAILABLE) from None
    if int(attempts) > LOGIN_MAX_FAILURES:
        raise HTTPException(429, detail=TOO_MANY)
    try:
        user = svc.authenticate(db, body.email, body.password)
    except svc.AuthError:
        db.commit()
        raise HTTPException(401, detail=GENERIC_LOGIN_ERROR) from None
    if not permissions_for(user.role_names):
        # Same answer as a wrong password: the admin sign-in reveals nothing about accounts.
        raise HTTPException(401, detail=GENERIC_LOGIN_ERROR)
    r.delete(attempts_key)
    db.commit()
    if user.mfa_enabled_at and user.mfa_secret:
        _set_step(response, r, {"user_id": str(user.id), "stage": "verify"})
        return {"mfa": "required"}
    secret = mfa.new_secret()
    _set_step(
        response,
        r,
        {"user_id": str(user.id), "stage": "setup", "secret": mfa.encrypt_secret(secret)},
    )
    return {"mfa": "setup", "secret": secret, "uri": mfa.provisioning_uri(user.email, secret)}


def _check_code(r: redis.Redis, user: User, secret: str, code: str) -> None:
    # Count the attempt before checking it (as the public login does), so a burst of parallel
    # guesses can't all slip under the limit.
    fails_key = f"rl:admin-code:{user.id}"
    pipe = r.pipeline()
    pipe.incr(fails_key)
    pipe.expire(fails_key, CODE_WINDOW_S, nx=True)
    attempts, _ = pipe.execute()
    if int(attempts) > CODE_ATTEMPTS:
        raise HTTPException(429, detail=TOO_MANY)
    step = mfa.matching_step(secret, code)
    used_key = f"admin-code-used:{mfa.code_fingerprint(user.id, step)}" if step is not None else ""
    if step is None or not r.set(used_key, 1, nx=True, ex=120):
        raise HTTPException(400, detail=BAD_CODE)
    r.delete(fails_key)


def _finish(
    request: Request, response: Response, db: Session, user: User, raw_step: str, r
) -> dict:
    r.delete(_step_key(raw_step))
    response.delete_cookie(STEP_COOKIE, path="/api/admin/auth")
    svc.revoke_session(db, request.cookies.get(SESSION_COOKIE))
    raw = svc.create_session(
        db, user, ip=client_ip(request), user_agent=request.headers.get("user-agent"), admin=True
    )
    audit(db, "admin.login", actor_id=user.id, ip=client_ip(request))
    db.commit()
    _set_session_cookie(response, raw, int(svc.ADMIN_SESSION_TTL.total_seconds()))
    return {"status": "signed_in"}


def _step_user(db: Session, data: dict) -> User:
    user = db.get(User, data["user_id"])
    if user is None or not permissions_for(user.role_names):
        raise HTTPException(401, detail=NO_STEP)
    return user


@router.post("/auth/mfa/setup", dependencies=[Depends(rate_limit("admin-mfa-ip", 30, 600))])
def mfa_setup(
    body: CodeIn,
    request: Request,
    response: Response,
    db: Session = Depends(get_db),
    r: redis.Redis = Depends(get_redis),
) -> dict:
    raw, data = _take_step(request, r)
    if data.get("stage") != "setup":
        raise HTTPException(401, detail=NO_STEP)
    user = _step_user(db, data)
    secret = mfa.decrypt_secret(data["secret"])
    if not secret:
        raise HTTPException(401, detail=NO_STEP)
    _check_code(r, user, secret, body.code)
    user.mfa_secret = data["secret"]
    user.mfa_enabled_at = datetime.now(UTC)
    audit(db, "admin.mfa_enrolled", actor_id=user.id, ip=client_ip(request))
    return _finish(request, response, db, user, raw, r)


@router.post("/auth/mfa", dependencies=[Depends(rate_limit("admin-mfa-ip", 30, 600))])
def mfa_verify(
    body: CodeIn,
    request: Request,
    response: Response,
    db: Session = Depends(get_db),
    r: redis.Redis = Depends(get_redis),
) -> dict:
    raw, data = _take_step(request, r)
    if data.get("stage") != "verify":
        raise HTTPException(401, detail=NO_STEP)
    user = _step_user(db, data)
    secret = mfa.decrypt_secret(user.mfa_secret or "")
    if not secret:
        raise HTTPException(401, detail=NO_STEP)
    _check_code(r, user, secret, body.code)
    return _finish(request, response, db, user, raw, r)


@router.get("/me")
def admin_me(user: User = Depends(require_admin_session)) -> dict:
    return {
        "id": str(user.id),
        "email": user.email,
        "full_name": user.full_name,
        "roles": sorted(r for r in user.role_names if r in ("admin", "super_admin")),
        "permissions": sorted(permissions_for(user.role_names)),
    }
