from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Request, Response
from sqlalchemy.orm import Session

from app.api.deps import SESSION_COOKIE, client_ip, current_user, require_verified
from app.core.db import get_db
from app.core.email import EmailSender, get_email_sender
from app.core.security import verify_password
from app.models import Role, User, UserRole
from app.resume.storage import delete_resume_file
from app.schemas.auth import AddRoleIn, MeOut, MePatchIn, PasswordConfirmIn
from app.services import auth as svc
from app.services.audit import audit
from app.services.uploads import delete_media

router = APIRouter(prefix="/me", tags=["me"])


def me_out(db: Session, user: User) -> MeOut:
    return MeOut(
        id=user.id,
        email=user.email,
        full_name=user.full_name,
        roles=sorted(user.role_names),
        email_verified=user.email_verified_at is not None,
        preferred_locale=user.preferred_locale,
        onboarding_complete=svc.onboarding_complete(db, user),
    )


@router.get("", response_model=MeOut)
def get_me(user: User = Depends(current_user), db: Session = Depends(get_db)) -> MeOut:
    return me_out(db, user)


@router.delete("", status_code=204)
def delete_me(
    body: PasswordConfirmIn,
    request: Request,
    background: BackgroundTasks,
    user: User = Depends(current_user),
    db: Session = Depends(get_db),
    mailer: EmailSender = Depends(get_email_sender),
) -> Response:
    if not verify_password(body.password, user.password_hash):
        raise HTTPException(
            403, detail={"code": "wrong_password", "message": "Password is incorrect."}
        )
    email, name, locale = user.email, user.full_name, user.preferred_locale
    media_keys = svc.delete_account(db, user)
    audit(
        db,
        "user.delete_account",
        actor_id=user.id,
        target_type="user",
        target_id=str(user.id),
        ip=client_ip(request),
    )
    db.commit()
    for key in media_keys:
        delete_media(key)  # each ignores keys that aren't its own kind
        delete_resume_file(key)
    background.add_task(mailer.send, email, "account_deleted", locale, {"name": name})
    response = Response(status_code=204)
    response.delete_cookie(SESSION_COOKIE, path="/")
    return response


@router.patch("", response_model=MeOut)
def patch_me(
    body: MePatchIn, user: User = Depends(current_user), db: Session = Depends(get_db)
) -> MeOut:
    if body.full_name is not None:
        user.full_name = body.full_name
    if body.preferred_locale is not None:
        user.preferred_locale = body.preferred_locale
    db.commit()
    return me_out(db, user)


@router.post("/roles", response_model=MeOut)
def add_role(
    body: AddRoleIn,
    request: Request,
    user: User = Depends(require_verified),
    db: Session = Depends(get_db),
) -> MeOut:
    if body.role not in user.role_names:
        user.roles.append(UserRole(role=Role(body.role)))
        audit(
            db,
            "user.add_role",
            actor_id=user.id,
            target_type="user",
            target_id=str(user.id),
            ip=client_ip(request),
            role=body.role,
        )
        db.commit()
    return me_out(db, user)
