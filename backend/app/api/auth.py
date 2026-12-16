import secrets

import redis
from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Request, Response
from sqlalchemy.orm import Session

from app.api.deps import SESSION_COOKIE, client_ip, current_user, rate_limit
from app.core.config import get_settings
from app.core.csrf import CSRF_COOKIE
from app.core.db import get_db
from app.core.email import EmailSender, get_email_sender
from app.core.ratelimit import RateLimiter
from app.core.redis import get_redis
from app.models import TokenPurpose, User, UserStatus
from app.notifications.queue import enqueue
from app.schemas.auth import EmailIn, LoginIn, RegisterIn, ResetPasswordIn, TokenIn
from app.services import auth as svc
from app.services.audit import audit

router = APIRouter(prefix="/auth", tags=["auth"])
GENERIC_LOGIN_ERROR = {"code": "invalid_credentials", "message": "Incorrect email or password."}
INVALID_LINK = {"code": "invalid_token", "message": "This link is invalid or has expired."}
LOGIN_MAX_FAILURES = 5
LOGIN_WINDOW_S = 900
UNAVAILABLE = {
    "code": "unavailable",
    "message": "Sign-in is temporarily unavailable. Try again shortly.",
}
TOO_MANY = {
    "code": "too_many_attempts",
    "message": "Too many sign-in attempts. Try again in 15 minutes.",
}


def _link(path: str, locale: str, token: str | None = None) -> str:
    base = f"{get_settings().FRONTEND_ORIGIN}/{locale}/{path}"
    return f"{base}?token={token}" if token else base


def _home(user) -> str:
    roles = user.role_names
    if "candidate" in roles:
        return "candidate/dashboard"
    return "employer/dashboard" if "employer" in roles else "onboarding"


def _set_session_cookie(response: Response, raw: str, max_age: int) -> None:
    response.set_cookie(
        SESSION_COOKIE,
        raw,
        max_age=max_age,
        httponly=True,
        samesite="lax",
        secure=get_settings().secure_cookies,
        path="/",
    )


@router.get("/csrf")
def csrf(request: Request, response: Response) -> dict[str, str]:
    token = request.cookies.get(CSRF_COOKIE) or secrets.token_urlsafe(32)
    response.set_cookie(
        CSRF_COOKIE,
        token,
        httponly=False,
        samesite="lax",
        secure=get_settings().secure_cookies,
        path="/",
        max_age=60 * 60 * 24 * 14,
    )
    return {"csrf_token": token}


@router.post("/register", status_code=201, dependencies=[Depends(rate_limit("register", 10, 3600))])
def register(
    body: RegisterIn,
    request: Request,
    background: BackgroundTasks,
    db: Session = Depends(get_db),
    r: redis.Redis = Depends(get_redis),
    mailer: EmailSender = Depends(get_email_sender),
) -> dict[str, str]:
    # Per-address cap so nobody can flood a victim's inbox, whatever IP they appear to use.
    if not RateLimiter(r, f"register-email:{body.email}", 3, 3600).hit():
        return {"status": "verification_sent"}
    result = svc.register(
        db,
        email=body.email,
        password=body.password,
        full_name=body.full_name,
        role=body.role,
        locale=body.locale,
    )
    user = result.user
    if result.created:
        audit(
            db,
            "user.register",
            actor_id=user.id,
            target_type="user",
            target_id=str(user.id),
            ip=client_ip(request),
            role=body.role,
        )
        context = {
            "name": user.full_name,
            "link": _link("verify-email", body.locale, result.verify_token),
        }
        db.commit()
        background.add_task(mailer.send, user.email, "verify_email", body.locale, context)
    else:
        locale = user.preferred_locale
        context = {
            "name": user.full_name,
            "login_link": _link("login", locale),
            "reset_link": _link("forgot-password", locale),
        }
        background.add_task(mailer.send, user.email, "account_exists", locale, context)
    return {"status": "verification_sent"}


@router.post("/verify-email")
def verify_email(body: TokenIn, db: Session = Depends(get_db)) -> dict[str, str]:
    try:
        user = svc.verify_email(db, body.token)
    except svc.AuthError:
        raise HTTPException(400, detail=INVALID_LINK) from None
    audit(db, "user.verify_email", actor_id=user.id, target_type="user", target_id=str(user.id))
    enqueue(
        db,
        user=user,
        kind="welcome",
        context={"link": _link(_home(user), user.preferred_locale)},
        dedupe_key=f"welcome:{user.id}",
    )
    db.commit()
    return {"status": "verified"}


@router.post("/login", dependencies=[Depends(rate_limit("login-ip", 20, 900))])
def login(
    body: LoginIn,
    request: Request,
    response: Response,
    db: Session = Depends(get_db),
    r: redis.Redis = Depends(get_redis),
) -> dict[str, str]:
    # Count the attempt before checking the password, atomically, so parallel guesses can't
    # all slip under the limit. Same path for known and unknown emails (no enumeration).
    attempts_key = f"rl:login-fail:{body.email}"
    try:
        pipe = r.pipeline()
        pipe.incr(attempts_key)
        pipe.expire(attempts_key, LOGIN_WINDOW_S, nx=True)
        attempts, _ = pipe.execute()
    except redis.RedisError:
        # Fail closed: without the counter there is no brute-force protection.
        raise HTTPException(503, detail=UNAVAILABLE) from None
    if int(attempts) > LOGIN_MAX_FAILURES:
        raise HTTPException(429, detail=TOO_MANY)
    try:
        user = svc.authenticate(db, body.email, body.password)
    except svc.AuthError as err:
        db.commit()
        if err.code == "suspended":
            raise HTTPException(
                403, detail={"code": "account_suspended", "message": "This account is suspended."}
            ) from None
        raise HTTPException(401, detail=GENERIC_LOGIN_ERROR) from None
    try:
        r.delete(attempts_key)
    except redis.RedisError:
        pass
    svc.revoke_session(db, request.cookies.get(SESSION_COOKIE))
    raw = svc.create_session(
        db, user, ip=client_ip(request), user_agent=request.headers.get("user-agent")
    )
    audit(db, "user.login", actor_id=user.id, ip=client_ip(request))
    db.commit()
    _set_session_cookie(response, raw, int(svc.SESSION_TTL.total_seconds()))
    return {"status": "signed_in"}


@router.post("/logout", status_code=204)
def logout(request: Request, response: Response, db: Session = Depends(get_db)) -> Response:
    svc.revoke_session(db, request.cookies.get(SESSION_COOKIE))
    db.commit()
    response = Response(status_code=204)
    response.delete_cookie(SESSION_COOKIE, path="/")
    return response


@router.post("/forgot-password", status_code=202)
def forgot_password(
    body: EmailIn,
    request: Request,
    background: BackgroundTasks,
    db: Session = Depends(get_db),
    r: redis.Redis = Depends(get_redis),
    mailer: EmailSender = Depends(get_email_sender),
) -> dict[str, str]:
    ip_ok = RateLimiter(r, f"forgot-ip:{client_ip(request) or 'unknown'}", 10, 3600).hit()
    email_ok = RateLimiter(r, f"forgot-email:{body.email}", 3, 3600).hit()
    user = svc.find_user(db, body.email)
    if ip_ok and email_ok and user and user.status == UserStatus.active:
        raw = svc.issue_token(db, user, TokenPurpose.reset_password)
        db.commit()
        context = {
            "name": user.full_name,
            "link": _link("reset-password", user.preferred_locale, raw),
        }
        background.add_task(
            mailer.send, user.email, "reset_password", user.preferred_locale, context
        )
    return {"status": "accepted"}


@router.post("/reset-password", dependencies=[Depends(rate_limit("reset", 10, 3600))])
def reset_password(
    body: ResetPasswordIn,
    request: Request,
    background: BackgroundTasks,
    db: Session = Depends(get_db),
    mailer: EmailSender = Depends(get_email_sender),
) -> dict[str, str]:
    try:
        user = svc.reset_password(db, body.token, body.password)
    except svc.AuthError:
        raise HTTPException(400, detail=INVALID_LINK) from None
    audit(db, "user.password_reset", actor_id=user.id, ip=client_ip(request))
    db.commit()
    context = {
        "name": user.full_name,
        "reset_link": _link("forgot-password", user.preferred_locale),
    }
    background.add_task(mailer.send, user.email, "password_changed", user.preferred_locale, context)
    return {"status": "password_reset"}


@router.post("/resend-verification", status_code=202)
def resend_verification(
    background: BackgroundTasks,
    user: User = Depends(current_user),
    db: Session = Depends(get_db),
    r: redis.Redis = Depends(get_redis),
    mailer: EmailSender = Depends(get_email_sender),
) -> dict[str, str]:
    if not RateLimiter(r, f"resend:{user.id}", 3, 3600).hit():
        raise HTTPException(
            429, detail={"code": "rate_limited", "message": "Too many requests. Try again later."}
        )
    if user.email_verified_at is None:
        raw = svc.issue_token(db, user, TokenPurpose.verify_email)
        db.commit()
        context = {
            "name": user.full_name,
            "link": _link("verify-email", user.preferred_locale, raw),
        }
        background.add_task(mailer.send, user.email, "verify_email", user.preferred_locale, context)
    return {"status": "accepted"}
