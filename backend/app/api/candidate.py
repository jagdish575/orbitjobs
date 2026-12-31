import redis
from fastapi import APIRouter, Depends, File, Query, UploadFile
from sqlalchemy.orm import Session

from app.api.deps import require_roles
from app.core.db import get_db
from app.core.redis import get_redis
from app.models import User
from app.schemas.matching import MatchesIn, RecommendedCard, RecommendedPage
from app.schemas.profile import CandidateProfileIn, CandidateProfileOut
from app.services import matching
from app.services import profile as svc
from app.services.uploads import delete_media, store_image

router = APIRouter(prefix="/candidate", tags=["candidate"])
candidate = require_roles("candidate")


@router.get("/profile", response_model=CandidateProfileOut)
def get_profile(user: User = Depends(candidate), db: Session = Depends(get_db)):
    profile = svc.get_or_create_profile(db, user)
    db.commit()
    return svc.profile_out(profile, user)


@router.put("/profile", response_model=CandidateProfileOut)
def put_profile(
    body: CandidateProfileIn, user: User = Depends(candidate), db: Session = Depends(get_db)
):
    profile = svc.get_or_create_profile(db, user)
    svc.update_profile(db, profile, body)
    db.commit()
    db.refresh(profile)
    return svc.profile_out(profile, user)


@router.post("/profile/photo", response_model=CandidateProfileOut)
def upload_photo(
    file: UploadFile = File(...), user: User = Depends(candidate), db: Session = Depends(get_db)
):
    profile = svc.get_or_create_profile(db, user)
    key = store_image(file)
    old, profile.photo_key = profile.photo_key, key
    db.commit()
    delete_media(old)
    return svc.profile_out(profile, user)


@router.post("/matches")
def batch_matches(
    body: MatchesIn, user: User = Depends(candidate), db: Session = Depends(get_db)
) -> dict[str, int | None]:
    """Match percents for a page of job cards; None where there is no score or no such job."""
    from sqlalchemy import select

    from app.models import PUBLIC_STATUSES, Job

    view = matching.view_for(db, user)
    jobs = {
        j.slug: j
        for j in db.scalars(
            select(Job).where(Job.slug.in_(body.slugs), Job.status.in_(PUBLIC_STATUSES))
        ).unique()
    }
    out: dict[str, int | None] = {}
    for slug in body.slugs:
        result = matching.score_job(view, jobs[slug]) if slug in jobs else None
        out[slug] = result.percent if result else None
    return out


@router.get("/recommended", response_model=RecommendedPage)
def recommended(
    page: int = Query(1, ge=1, le=100),
    page_size: int = Query(20, ge=1, le=50),
    user: User = Depends(candidate),
    db: Session = Depends(get_db),
    r: redis.Redis = Depends(get_redis),
):
    from sqlalchemy import select

    from app.models import PUBLIC_STATUSES, Job
    from app.services.job_search import card

    ranked = matching.recommended_ids(db, user, r)
    window = ranked[(page - 1) * page_size : page * page_size]
    # The ranking is cached for minutes; a job closed or deleted since then must not show.
    jobs = {
        str(j.id): j
        for j in db.scalars(
            select(Job).where(Job.id.in_([i for i, _ in window]), Job.status.in_(PUBLIC_STATUSES))
        ).unique()
    }
    items = [
        RecommendedCard(**card(jobs[i]).model_dump(), match_percent=p)
        for i, p in window
        if i in jobs
    ]
    return RecommendedPage(items=items, total=len(ranked), page=page, page_size=page_size)
