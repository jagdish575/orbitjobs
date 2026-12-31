import uuid

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.api.deps import client_ip, rate_limit, require_roles
from app.core.db import get_db
from app.models import Company, EmployerProfile, Job, User
from app.schemas.employer_jobs import EmployerJobOut, EmployerJobPage, JobIn
from app.services import employer_jobs as svc
from app.services import employer_stats
from app.services.audit import audit

router = APIRouter(prefix="/employer", tags=["employer-jobs"])
employer = require_roles("employer")
NOT_FOUND = {"code": "not_found", "message": "Job not found."}


def _company(db: Session, user: User) -> Company:
    profile = db.get(EmployerProfile, user.id)
    if profile is None:
        raise HTTPException(
            404, detail={"code": "no_employer_profile", "message": "Set up your company first."}
        )
    return db.get(Company, profile.company_id)


def _job(db: Session, company: Company, job_id: uuid.UUID) -> Job:
    job = svc.get_company_job(db, company.id, job_id)
    if job is None:
        raise HTTPException(404, detail=NOT_FOUND)
    return job


def _save(db, user, company, body, job, fetch, request, action) -> EmployerJobOut:
    try:
        saved = svc.submit_job(db, user, company, body, job=job, fetch=fetch)
    except svc.EmployerJobError as err:  # raised before anything is changed
        raise HTTPException(err.status, detail={"code": err.code, "message": err.message}) from None
    audit(
        db,
        action,
        actor_id=user.id,
        target_type="job",
        target_id=str(saved.id),
        ip=client_ip(request),
        status=str(saved.status),
    )
    db.commit()
    return svc.job_out(saved)


@router.get("/jobs", response_model=EmployerJobPage)
def list_jobs(
    status: str | None = Query(None, max_length=30),
    page: int = Query(1, ge=1, le=500),
    page_size: int = Query(20, ge=1, le=100),
    user: User = Depends(employer),
    db: Session = Depends(get_db),
):
    company = _company(db, user)
    query = svc.company_jobs(db, company.id)
    if status:
        query = query.where(Job.status == status)
    total = db.scalar(select(func.count()).select_from(query.subquery())) or 0
    rows = db.scalars(
        query.order_by(Job.created_at.desc(), Job.id)
        .offset((page - 1) * page_size)
        .limit(page_size)
    ).unique()
    return EmployerJobPage(
        items=[svc.job_out(j) for j in rows], total=total, page=page, page_size=page_size
    )


@router.post(
    "/jobs",
    status_code=201,
    response_model=EmployerJobOut,
    dependencies=[Depends(rate_limit("employer-job-save", 60, 3600))],
)
def create_job(
    body: JobIn,
    request: Request,
    user: User = Depends(employer),
    db: Session = Depends(get_db),
    fetch=Depends(svc.get_apply_fetch),
):
    return _save(db, user, _company(db, user), body, None, fetch, request, "job.create")


@router.get("/jobs/{job_id}", response_model=EmployerJobOut)
def get_job(job_id: uuid.UUID, user: User = Depends(employer), db: Session = Depends(get_db)):
    return svc.job_out(_job(db, _company(db, user), job_id))


@router.put(
    "/jobs/{job_id}",
    response_model=EmployerJobOut,
    dependencies=[Depends(rate_limit("employer-job-save", 60, 3600))],
)
def update_job(
    job_id: uuid.UUID,
    body: JobIn,
    request: Request,
    user: User = Depends(employer),
    db: Session = Depends(get_db),
    fetch=Depends(svc.get_apply_fetch),
):
    company = _company(db, user)
    return _save(db, user, company, body, _job(db, company, job_id), fetch, request, "job.update")


@router.post("/jobs/{job_id}/close", response_model=EmployerJobOut)
def close_job(
    job_id: uuid.UUID,
    request: Request,
    user: User = Depends(employer),
    db: Session = Depends(get_db),
):
    try:
        job = svc.close_job(_job(db, _company(db, user), job_id))
    except svc.EmployerJobError as err:
        raise HTTPException(err.status, detail={"code": err.code, "message": err.message}) from None
    audit(
        db,
        "job.close",
        actor_id=user.id,
        target_type="job",
        target_id=str(job.id),
        ip=client_ip(request),
    )
    db.commit()
    return svc.job_out(job)


@router.get("/stats")
def stats(
    days: int = Query(30),
    user: User = Depends(employer),
    db: Session = Depends(get_db),
):
    """Views, saves and Apply clicks for the company's own jobs. Not applications: those
    happen on the employer's site."""
    if days not in (7, 30, 90):
        raise HTTPException(
            422, detail={"code": "invalid_range", "message": "Choose 7, 30 or 90 days."}
        )
    return employer_stats.company_stats(db, _company(db, user).id, days)


@router.get("/history")
def hiring_history(user: User = Depends(employer), db: Session = Depends(get_db)):
    return {"items": employer_stats.history(db, _company(db, user).id)}
