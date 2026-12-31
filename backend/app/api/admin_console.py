"""Admin console routes (Phase 4). Every route checks a permission on the server; every change
is audited."""

import uuid
from datetime import date
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from pydantic import AfterValidator, BaseModel, ConfigDict, Field
from sqlalchemy.orm import Session

from app.api.deps import client_ip, require_permission
from app.core.db import get_db
from app.models import JobStatus, User
from app.schemas.common import Country, Currency
from app.schemas.employer_jobs import MIN_DESCRIPTION, Line, _apply_url, _text
from app.services import admin_jobs as svc
from app.services.audit import audit
from app.services.employer_jobs import get_apply_fetch

router = APIRouter(prefix="/admin", tags=["admin-console"])
moderate = require_permission("jobs.moderate")


def _fail(err: svc.AdminJobError):
    raise HTTPException(err.status, detail={"code": err.code, "message": err.message}) from None


def _min_description(v: str) -> str:
    if len(v) < MIN_DESCRIPTION:
        raise ValueError(f"Write a description of at least {MIN_DESCRIPTION} characters.")
    return v


class JobPatch(BaseModel):
    """Fields an admin may correct. Status changes go through the action routes."""

    model_config = ConfigDict(extra="forbid")

    title: str | None = Field(default=None, min_length=3, max_length=200)
    description: Annotated[str, AfterValidator(_text), AfterValidator(_min_description)] | None = (
        Field(default=None, max_length=20_000)
    )
    location_text: Line = Field(default=None, max_length=200)
    country: Country = None
    city: Line = Field(default=None, max_length=120)
    workplace_type: Literal["onsite", "hybrid", "remote"] | None = None
    employment_type: (
        Literal["full_time", "part_time", "contract", "internship", "temporary"] | None
    ) = None
    experience_min: int | None = Field(default=None, ge=0, le=60)
    experience_max: int | None = Field(default=None, ge=0, le=60)
    salary_min: int | None = Field(default=None, ge=0, le=100_000_000)
    salary_max: int | None = Field(default=None, ge=0, le=100_000_000)
    salary_currency: Currency = None
    salary_period: Literal["year", "month", "hour"] | None = None
    application_url: Annotated[str, AfterValidator(_apply_url)] | None = Field(
        default=None, max_length=2000
    )
    category: str | None = Field(default=None, max_length=80)


class RejectIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    reason: str = Field(min_length=3, max_length=500)


@router.get("/overview")
def get_overview(
    _: User = Depends(require_permission("overview.view")), db: Session = Depends(get_db)
):
    return svc.overview(db)


@router.get("/jobs")
def list_jobs(
    q: str | None = Query(None, max_length=200),
    status: JobStatus | None = None,
    origin: Literal["discovery", "employer"] | None = None,
    company: str | None = Query(None, max_length=220),
    source_id: uuid.UUID | None = None,
    date_from: date | None = Query(None, alias="from"),
    date_to: date | None = Query(None, alias="to"),
    page: int = Query(1, ge=1, le=1000),
    page_size: int = Query(50, ge=1, le=100),
    _: User = Depends(moderate),
    db: Session = Depends(get_db),
):
    rows, total = svc.search(
        db,
        q=q,
        status=status,
        origin=origin,
        company=company,
        source_id=source_id,
        date_from=date_from,
        date_to=date_to,
        page=page,
        page_size=page_size,
    )
    return {
        "items": [svc.job_row(j) for j in rows],
        "total": total,
        "page": page,
        "page_size": page_size,
    }


def _job(db: Session, job_id: uuid.UUID):
    try:
        return svc.job_or_404(db, job_id)
    except svc.AdminJobError as err:
        _fail(err)


@router.get("/jobs/{job_id}")
def get_job(job_id: uuid.UUID, _: User = Depends(moderate), db: Session = Depends(get_db)):
    return svc.detail(db, _job(db, job_id))


def _audit(db, request, user, action, job, **details):
    audit(
        db,
        action,
        actor_id=user.id,
        target_type="job",
        target_id=str(job.id),
        ip=client_ip(request),
        status=str(job.status),
        **details,
    )


@router.patch("/jobs/{job_id}")
def patch_job(
    job_id: uuid.UUID,
    body: JobPatch,
    request: Request,
    user: User = Depends(moderate),
    db: Session = Depends(get_db),
):
    job = _job(db, job_id)
    changes = body.model_dump(exclude_unset=True)
    try:
        svc.update(db, job, changes)
    except svc.AdminJobError as err:  # raised before the job is changed
        _fail(err)
    _audit(db, request, user, "job.update", job, fields=sorted(changes))
    db.commit()
    return svc.job_full(job)


def _action(name: str, fn):
    def endpoint(
        job_id: uuid.UUID,
        request: Request,
        user: User = Depends(moderate),
        db: Session = Depends(get_db),
    ):
        job = _job(db, job_id)
        try:
            fn(job)
        except svc.AdminJobError as err:
            _fail(err)
        _audit(db, request, user, f"job.{name}", job)
        db.commit()
        return svc.job_row(job)

    endpoint.__name__ = f"job_{name}"
    router.add_api_route(f"/jobs/{{job_id}}/{name}", endpoint, methods=["POST"], name=f"job_{name}")


for _name, _fn in (
    ("approve", svc.approve),
    ("expire", svc.expire),
    ("delete", svc.delete),
    ("restore", svc.restore),
):
    _action(_name, _fn)


@router.post("/jobs/{job_id}/reject")
def reject_job(
    job_id: uuid.UUID,
    body: RejectIn,
    request: Request,
    user: User = Depends(moderate),
    db: Session = Depends(get_db),
):
    job = _job(db, job_id)
    try:
        svc.reject(job)
    except svc.AdminJobError as err:
        _fail(err)
    _audit(db, request, user, "job.reject", job, reason=body.reason)
    db.commit()
    return svc.job_row(job)


@router.post("/jobs/{job_id}/reverify")
def reverify_job(
    job_id: uuid.UUID,
    request: Request,
    user: User = Depends(moderate),
    db: Session = Depends(get_db),
    fetch=Depends(get_apply_fetch),
):
    job = _job(db, job_id)
    try:
        outcome = svc.reverify(db, job, fetch)
    except svc.AdminJobError as err:
        _fail(err)
    _audit(db, request, user, "job.reverify", job, outcome=outcome)
    db.commit()
    return svc.job_row(job) | {"outcome": outcome}
