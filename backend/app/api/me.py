from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Request, Response
from sqlalchemy.orm import Session

from app.api.deps import SESSION_COOKIE, client_ip, current_user
from app.core.db import get_db
from app.core.email import EmailSender, get_email_sender
from app.core.security import verify_password
from app.models import User
from app.schemas.auth import MeOut, PasswordConfirmIn
from app.services import auth as svc
from app.services.audit import audit

router = APIRouter(prefix="/me", tags=["me"])


def me_out(db: Session, user: User) -> MeOut:
    return MeOut(id=user.id, email=user.email, full_name=user.full_name,
                 roles=sorted(user.role_names), email_verified=user.email_verified_at is not None,
                 preferred_locale=user.preferred_locale,
                 onboarding_complete=svc.onboarding_complete(db, user))


@router.get("", response_model=MeOut)
def get_me(user: User = Depends(current_user), db: Session = Depends(get_db)) -> MeOut:
    return me_out(db, user)


@router.delete("", status_code=204)
def delete_me(body: PasswordConfirmIn, request: Request, background: BackgroundTasks,
              user: User = Depends(current_user), db: Session = Depends(get_db),
              mailer: EmailSender = Depends(get_email_sender)) -> Response:
    if not verify_password(body.password, user.password_hash):
        raise HTTPException(403, detail={"code": "wrong_password",
                                         "message": "Password is incorrect."})
    email, name, locale = user.email, user.full_name, user.preferred_locale
    svc.delete_account(db, user)
    audit(db, "user.delete_account", actor_id=user.id, target_type="user",
          target_id=str(user.id), ip=client_ip(request))
    db.commit()
    background.add_task(mailer.send, email, "account_deleted", locale, {"name": name})
    response = Response(status_code=204)
    response.delete_cookie(SESSION_COOKIE, path="/")
    return response
