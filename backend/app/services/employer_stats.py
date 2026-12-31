"""Our own job analytics: page views (from the beacon), saves and Apply clicks. There is no
"applicants" figure, because applications happen on the employer's own site."""

import re
import uuid
from datetime import UTC, datetime, timedelta

import redis
from sqlalchemy import Date, cast, func, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.security import keyed_hash
from app.models import Job, JobPageView, JobStatus, OutboundClick, SavedJob
from app.models.job import PUBLIC_STATUSES

VIEW_WINDOW_S = 30 * 60
BOT = re.compile(r"bot|crawl|spider|preview|slurp|headless", re.I)
HISTORY_STATUSES = (JobStatus.closed, JobStatus.expired)


def record_view(db: Session, r: redis.Redis, job: Job, ip: str, user_agent: str) -> bool:
    """Count one view per visitor and job every 30 minutes. Returns whether it counted."""
    if job.status not in PUBLIC_STATUSES or not user_agent.strip() or BOT.search(user_agent):
        return False
    key = "pv:" + keyed_hash(f"{ip}|{job.id}", get_settings().SECRET_KEY)
    try:
        if not r.set(key, 1, nx=True, ex=VIEW_WINDOW_S):
            return False
    except redis.RedisError:
        return False  # without the window a reload would count again; skip rather than inflate
    today = datetime.now(UTC).date()
    db.execute(
        insert(JobPageView)
        .values(job_id=job.id, day=today, views=1)
        .on_conflict_do_update(
            index_elements=["job_id", "day"], set_={"views": JobPageView.views + 1}
        )
    )
    return True


def _company_jobs(company_id: uuid.UUID):
    return select(Job.id).where(
        Job.company_id == company_id, Job.origin == "employer", Job.status != JobStatus.deleted
    )


def company_stats(db: Session, company_id: uuid.UUID, days: int) -> dict:
    today = datetime.now(UTC).date()
    start = today - timedelta(days=days - 1)
    start_at = datetime.combine(start, datetime.min.time(), tzinfo=UTC)
    job_ids = _company_jobs(company_id).scalar_subquery()

    view_rows = db.execute(
        select(JobPageView.job_id, JobPageView.day, JobPageView.views).where(
            JobPageView.job_id.in_(job_ids), JobPageView.day >= start
        )
    ).all()
    click_day = cast(func.timezone("UTC", OutboundClick.created_at), Date)
    click_rows = db.execute(
        select(OutboundClick.job_id, click_day, func.count())
        .where(OutboundClick.job_id.in_(job_ids), OutboundClick.created_at >= start_at)
        .group_by(OutboundClick.job_id, click_day)
    ).all()
    save_rows = db.execute(
        select(SavedJob.job_id, func.count())
        .where(SavedJob.job_id.in_(job_ids), SavedJob.created_at >= start_at)
        .group_by(SavedJob.job_id)
    ).all()

    per_job: dict[uuid.UUID, dict] = {}
    series = {start + timedelta(days=i): {"views": 0, "apply_clicks": 0} for i in range(days)}

    def bucket(job_id):
        return per_job.setdefault(job_id, {"views": 0, "saves": 0, "apply_clicks": 0})

    for job_id, day, n in view_rows:
        bucket(job_id)["views"] += n
        if day in series:
            series[day]["views"] += n
    for job_id, day, n in click_rows:
        bucket(job_id)["apply_clicks"] += n
        if day in series:
            series[day]["apply_clicks"] += n
    for job_id, n in save_rows:
        bucket(job_id)["saves"] += n

    jobs = db.execute(
        select(Job.id, Job.slug, Job.title, Job.status, Job.published_at)
        .where(Job.id.in_(job_ids))
        .order_by(Job.created_at.desc())
    ).all()
    job_items = [
        {
            "id": str(j.id),
            "slug": j.slug,
            "title": j.title,
            "status": str(j.status),
            "published_at": j.published_at,
            **per_job.get(j.id, {"views": 0, "saves": 0, "apply_clicks": 0}),
        }
        for j in jobs
    ]
    totals = {
        key: sum(item[key] for item in job_items) for key in ("views", "saves", "apply_clicks")
    }
    return {
        "days": days,
        "totals": totals,
        "jobs": job_items,
        "series": [{"day": d.isoformat(), **v} for d, v in sorted(series.items())],
    }


def history(db: Session, company_id: uuid.UUID) -> list[dict]:
    rows = db.scalars(
        select(Job)
        .where(
            Job.company_id == company_id,
            Job.origin == "employer",
            Job.status.in_(HISTORY_STATUSES),
        )
        .order_by(Job.updated_at.desc())
    ).unique()
    return [
        {
            "id": str(j.id),
            "slug": j.slug,
            "title": j.title,
            "status": str(j.status),
            "published_at": j.published_at,
            "closed_at": j.updated_at,
        }
        for j in rows
    ]
