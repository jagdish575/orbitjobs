"""Saved jobs, recently viewed jobs and the candidate's own application tracker. Applying happens
on the employer's site, so an application here is only what the candidate records."""

from datetime import UTC, datetime

from fastapi import HTTPException
from sqlalchemy import delete, func, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from app.models import (
    PUBLIC_STATUSES,
    VISIBLE_DETAIL_STATUSES,
    Job,
    JobApplication,
    JobStatus,
    JobView,
    Resume,
    SavedJob,
    User,
)
from app.schemas.candidate_jobs import (
    ApplicationIn,
    ApplicationOut,
    CandidateJobCard,
    SavedItem,
    Summary,
    ViewItem,
)
from app.services.job_search import card

MAX_VIEWS = 50


def _job(db: Session, slug: str, statuses=VISIBLE_DETAIL_STATUSES) -> Job:
    job = db.scalar(select(Job).where(Job.slug == slug, Job.status.in_(statuses)))
    if job is None:
        raise HTTPException(404, detail={"code": "job_not_found", "message": "Job not found."})
    return job


def job_card(job: Job) -> CandidateJobCard:
    return CandidateJobCard(**card(job).model_dump(), open=job.status in PUBLIC_STATUSES)


def save(db: Session, user: User, slug: str) -> None:
    job = _job(db, slug, PUBLIC_STATUSES)
    db.execute(insert(SavedJob).values(user_id=user.id, job_id=job.id).on_conflict_do_nothing())


def unsave(db: Session, user: User, slug: str) -> None:
    # Any status: a saved job may since have been closed, sent to review or deleted.
    job = _job(db, slug, tuple(JobStatus))
    db.execute(delete(SavedJob).where(SavedJob.user_id == user.id, SavedJob.job_id == job.id))


def saved(db: Session, user: User) -> list[SavedItem]:
    rows = db.execute(
        select(SavedJob.created_at, Job)
        .join(Job, Job.id == SavedJob.job_id)
        .where(SavedJob.user_id == user.id, Job.status != JobStatus.deleted)
        .order_by(SavedJob.created_at.desc())
    ).unique()
    return [SavedItem(**job_card(job).model_dump(), saved_at=at) for at, job in rows]


def record_view(db: Session, user: User, slug: str) -> None:
    job = _job(db, slug)
    now = datetime.now(UTC)
    db.execute(
        insert(JobView)
        .values(user_id=user.id, job_id=job.id, viewed_at=now)
        .on_conflict_do_update(index_elements=["user_id", "job_id"], set_={"viewed_at": now})
    )
    keep = (
        select(JobView.job_id)
        .where(JobView.user_id == user.id)
        .order_by(JobView.viewed_at.desc())
        .limit(MAX_VIEWS)
    )
    db.execute(delete(JobView).where(JobView.user_id == user.id, JobView.job_id.not_in(keep)))


def views(db: Session, user: User, limit: int) -> list[ViewItem]:
    rows = db.execute(
        select(JobView.viewed_at, Job)
        .join(Job, Job.id == JobView.job_id)
        .where(JobView.user_id == user.id, Job.status != JobStatus.deleted)
        .order_by(JobView.viewed_at.desc())
        .limit(limit)
    ).unique()
    return [ViewItem(**job_card(job).model_dump(), viewed_at=at) for at, job in rows]


def _application_out(app: JobApplication, job: Job) -> ApplicationOut:
    return ApplicationOut(
        id=app.id,
        status=app.status,
        notes=app.notes,
        applied_at=app.applied_at,
        updated_at=app.updated_at,
        job=job_card(job),
    )


def upsert_application(db: Session, user: User, slug: str, body: ApplicationIn) -> ApplicationOut:
    job = _job(db, slug)
    app = db.scalar(
        select(JobApplication).where(
            JobApplication.user_id == user.id, JobApplication.job_id == job.id
        )
    )
    if app is None:
        app = JobApplication(user_id=user.id, job_id=job.id, status=body.status)
        db.add(app)
    app.status = body.status
    if "notes" in body.model_fields_set:
        app.notes = body.notes
    app.updated_at = datetime.now(UTC)
    db.flush()
    db.refresh(app)
    return _application_out(app, job)


def delete_application(db: Session, user: User, slug: str) -> None:
    job = _job(db, slug)
    db.execute(
        delete(JobApplication).where(
            JobApplication.user_id == user.id, JobApplication.job_id == job.id
        )
    )


def applications(db: Session, user: User, status: str | None) -> list[ApplicationOut]:
    query = (
        select(JobApplication, Job)
        .join(Job, Job.id == JobApplication.job_id)
        .where(JobApplication.user_id == user.id)
        .order_by(JobApplication.updated_at.desc())
    )
    if status:
        query = query.where(JobApplication.status == status)
    return [_application_out(app, job) for app, job in db.execute(query).unique()]


def summary(db: Session, user: User) -> Summary:
    saved_count = db.scalar(
        select(func.count())
        .select_from(SavedJob)
        .join(Job, Job.id == SavedJob.job_id)
        .where(SavedJob.user_id == user.id, Job.status != JobStatus.deleted)
    )
    by_status = dict(
        db.execute(
            select(JobApplication.status, func.count())
            .where(JobApplication.user_id == user.id)
            .group_by(JobApplication.status)
        ).all()
    )
    has_resume = bool(db.scalar(select(Resume.id).where(Resume.user_id == user.id).limit(1)))
    return Summary(
        saved=saved_count or 0,
        applications_by_status=by_status,
        recent_views=views(db, user, 6),
        has_resume=has_resume,
    )
