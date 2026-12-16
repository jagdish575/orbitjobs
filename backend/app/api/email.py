"""One-click unsubscribe (RFC 8058). The signed token is the credential: no session, no CSRF,
so mail clients can POST it directly from the List-Unsubscribe header."""

import uuid

from fastapi import APIRouter, Depends, HTTPException, Request
from sqlalchemy.orm import Session

from app.core.db import get_db
from app.models import JobAlert, NotificationPreference
from app.notifications.tokens import read_token

router = APIRouter(prefix="/email", tags=["email"])
UNSUBSCRIBE_PATH = "/api/email/unsubscribe"
INVALID = {"code": "invalid_token", "message": "This unsubscribe link is not valid."}


def _parse(token: str | None) -> tuple[uuid.UUID, str, str]:
    if not token:
        raise HTTPException(400, detail=INVALID)
    try:
        return read_token(token)
    except ValueError:
        raise HTTPException(400, detail=INVALID) from None


@router.get("/unsubscribe")
def preview(token: str | None = None) -> dict:
    _, kind, scope = _parse(token)
    return {"kind": kind, "scope": scope, "valid": True}


@router.post("/unsubscribe")
async def unsubscribe(request: Request, db: Session = Depends(get_db)) -> dict:
    token = request.query_params.get("token")
    if not token and "form" in request.headers.get("content-type", ""):
        token = (await request.form()).get("token")
    user_id, kind, scope = _parse(token)
    if kind == "job_alert":
        try:
            alert = db.get(JobAlert, uuid.UUID(scope))
        except ValueError:
            alert = None
        if alert is None or alert.user_id != user_id:
            raise HTTPException(404)
        alert.frequency = "off"
    elif kind in ("digest_daily", "digest_weekly", "profile_reminder"):
        prefs = db.get(NotificationPreference, user_id)
        if prefs is None:
            prefs = NotificationPreference(user_id=user_id)
            db.add(prefs)
        if kind == "profile_reminder":
            prefs.reminders = False
        else:
            prefs.digest = "off"
    else:
        raise HTTPException(400, detail=INVALID)
    db.commit()
    return {"kind": kind, "scope": scope}
