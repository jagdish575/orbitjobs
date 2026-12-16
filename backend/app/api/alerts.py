import uuid

from fastapi import APIRouter, Depends, HTTPException, Response
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.api.candidate import candidate
from app.core.db import get_db
from app.models import JobAlert, NotificationPreference, User
from app.schemas.alerts import (
    AlertIn,
    AlertList,
    AlertOut,
    AlertPatch,
    PreferencesIO,
    PreferencesPatch,
)

router = APIRouter(prefix="/candidate", tags=["alerts"])
MAX_ALERTS = 10


def preferences(db: Session, user: User) -> NotificationPreference:
    prefs = db.get(NotificationPreference, user.id)
    if prefs is None:
        prefs = NotificationPreference(user_id=user.id)
        db.add(prefs)
        db.flush()
        db.refresh(prefs)
    return prefs


def _own_alert(db: Session, user: User, alert_id: uuid.UUID) -> JobAlert:
    alert = db.get(JobAlert, alert_id)
    if alert is None or alert.user_id != user.id:
        raise HTTPException(404)
    return alert


@router.get("/alerts", response_model=AlertList)
def list_alerts(user: User = Depends(candidate), db: Session = Depends(get_db)):
    rows = db.scalars(
        select(JobAlert).where(JobAlert.user_id == user.id).order_by(JobAlert.created_at)
    )
    return AlertList(items=[AlertOut.model_validate(a) for a in rows])


@router.post("/alerts", status_code=201, response_model=AlertOut)
def create_alert(body: AlertIn, user: User = Depends(candidate), db: Session = Depends(get_db)):
    count = db.scalar(select(func.count()).select_from(JobAlert).where(JobAlert.user_id == user.id))
    if count >= MAX_ALERTS:
        raise HTTPException(
            409,
            detail={"code": "alert_limit", "message": "You can have up to 10 alerts."},
        )
    alert = JobAlert(
        user_id=user.id,
        name=body.name.strip(),
        query=body.query,
        frequency=body.frequency or preferences(db, user).alert_default,
        min_match=body.min_match,
    )
    db.add(alert)
    db.commit()
    db.refresh(alert)
    return AlertOut.model_validate(alert)


@router.patch("/alerts/{alert_id}", response_model=AlertOut)
def update_alert(
    alert_id: uuid.UUID,
    body: AlertPatch,
    user: User = Depends(candidate),
    db: Session = Depends(get_db),
):
    alert = _own_alert(db, user, alert_id)
    for key in body.model_fields_set:
        value = getattr(body, key)
        if key in ("name", "query", "frequency") and value is None:
            continue
        setattr(alert, key, value.strip() if key == "name" else value)
    db.commit()
    db.refresh(alert)
    return AlertOut.model_validate(alert)


@router.delete("/alerts/{alert_id}", status_code=204)
def delete_alert(
    alert_id: uuid.UUID, user: User = Depends(candidate), db: Session = Depends(get_db)
):
    db.delete(_own_alert(db, user, alert_id))
    db.commit()
    return Response(status_code=204)


@router.get("/notifications", response_model=PreferencesIO)
def get_preferences(user: User = Depends(candidate), db: Session = Depends(get_db)):
    prefs = preferences(db, user)
    db.commit()
    return PreferencesIO.model_validate(prefs)


@router.put("/notifications", response_model=PreferencesIO)
def put_preferences(
    body: PreferencesPatch, user: User = Depends(candidate), db: Session = Depends(get_db)
):
    prefs = preferences(db, user)
    for key in body.model_fields_set:
        value = getattr(body, key)
        if value is not None:
            setattr(prefs, key, value)
    db.commit()
    return PreferencesIO.model_validate(prefs)
