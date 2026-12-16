from fastapi import APIRouter, Depends, Query, Response
from sqlalchemy.orm import Session

from app.api.candidate import candidate
from app.core.db import get_db
from app.models import User
from app.schemas.candidate_jobs import (
    ApplicationIn,
    ApplicationOut,
    ApplicationStatus,
    Items,
    SavedItem,
    Summary,
    ViewItem,
)
from app.services import candidate_features as svc

router = APIRouter(prefix="/candidate", tags=["candidate"])


@router.put("/saved/{slug}", status_code=204)
def save(slug: str, user: User = Depends(candidate), db: Session = Depends(get_db)):
    svc.save(db, user, slug)
    db.commit()
    return Response(status_code=204)


@router.delete("/saved/{slug}", status_code=204)
def unsave(slug: str, user: User = Depends(candidate), db: Session = Depends(get_db)):
    svc.unsave(db, user, slug)
    db.commit()
    return Response(status_code=204)


@router.get("/saved", response_model=Items[SavedItem])
def saved(user: User = Depends(candidate), db: Session = Depends(get_db)):
    return Items[SavedItem](items=svc.saved(db, user))


@router.post("/views/{slug}", status_code=204)
def view(slug: str, user: User = Depends(candidate), db: Session = Depends(get_db)):
    svc.record_view(db, user, slug)
    db.commit()
    return Response(status_code=204)


@router.get("/views", response_model=Items[ViewItem])
def views(
    limit: int = Query(6, ge=1, le=50),
    user: User = Depends(candidate),
    db: Session = Depends(get_db),
):
    return Items[ViewItem](items=svc.views(db, user, limit))


@router.get("/applications", response_model=Items[ApplicationOut])
def applications(
    status: ApplicationStatus | None = None,
    user: User = Depends(candidate),
    db: Session = Depends(get_db),
):
    return Items[ApplicationOut](items=svc.applications(db, user, status))


@router.put("/applications/{slug}", response_model=ApplicationOut)
def put_application(
    slug: str, body: ApplicationIn, user: User = Depends(candidate), db: Session = Depends(get_db)
):
    out = svc.upsert_application(db, user, slug, body)
    db.commit()
    return out


@router.delete("/applications/{slug}", status_code=204)
def delete_application(slug: str, user: User = Depends(candidate), db: Session = Depends(get_db)):
    svc.delete_application(db, user, slug)
    db.commit()
    return Response(status_code=204)


@router.get("/summary", response_model=Summary)
def summary(user: User = Depends(candidate), db: Session = Depends(get_db)):
    return svc.summary(db, user)
