from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from fastapi.responses import RedirectResponse
from sqlalchemy.orm import Session

from app.api.deps import client_ip, optional_user, require_roles
from app.core.config import get_settings
from app.core.db import get_db
from app.core.security import keyed_hash
from app.models import OutboundClick, User
from app.schemas.job import JobDetail, JobPage, JobSearchParams
from app.schemas.matching import MatchOut, MatchUnavailable
from app.services import job_search as svc
from app.services import matching

router = APIRouter(prefix="/jobs", tags=["jobs"])
candidate = require_roles("candidate")


@router.get("", response_model=JobPage)
def search_jobs(params: Annotated[JobSearchParams, Query()], db: Session = Depends(get_db)):
    return svc.search(db, params)


def _job_or_404(db: Session, slug: str):
    job = svc.get_detail(db, slug)
    if job is None:
        raise HTTPException(404, detail={"code": "job_not_found", "message": "Job not found."})
    return job


@router.get("/{slug}", response_model=JobDetail)
def job_detail(slug: str, db: Session = Depends(get_db)):
    return svc.detail(_job_or_404(db, slug))


@router.get("/{slug}/match", response_model=MatchOut | MatchUnavailable)
def job_match(slug: str, user: User = Depends(candidate), db: Session = Depends(get_db)):
    result = matching.score_job(matching.view_for(db, user), _job_or_404(db, slug))
    return matching.match_out(result) if result else MatchUnavailable()


@router.get("/{slug}/apply", response_class=RedirectResponse, status_code=302)
def apply(
    slug: str,
    request: Request,
    db: Session = Depends(get_db),
    user: User | None = Depends(optional_user),
) -> RedirectResponse:
    """Record the outbound click, then send the user to the employer's original page."""
    job = _job_or_404(db, slug)
    url = svc.applicable_url(job)
    if url is None:
        raise HTTPException(
            404,
            detail={"code": "no_application_url", "message": "No application link is available."},
        )
    ip = client_ip(request) or "unknown"
    db.add(
        OutboundClick(
            job_id=job.id,
            user_id=user.id if user else None,
            ip_hash=keyed_hash(ip, get_settings().SECRET_KEY),
        )
    )
    db.commit()
    return RedirectResponse(
        url, status_code=302, headers={"Referrer-Policy": "origin", "Cache-Control": "no-store"}
    )
