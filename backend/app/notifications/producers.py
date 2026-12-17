"""Turning new jobs into alert emails, profile digests and profile reminders.

Rules that keep this honest: nothing is sent without at least one job; a job is never sent to
the same person twice; at most one instant alert email per person per hour (later alerts wait
for the next run, their jobs kept); digests and reminders are opt-in."""

from datetime import UTC, datetime, timedelta
from urllib.parse import urlencode

from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.models import (
    PUBLIC_STATUSES,
    CandidateProfile,
    Company,
    EmailNotification,
    Job,
    JobAlert,
    NotificationJob,
    NotificationPreference,
    User,
    UserStatus,
)
from app.notifications.queue import enqueue
from app.schemas.job import JobSearchParams
from app.services.job_search import _apply_filters
from app.services.matching import ProfileView, score_job
from app.services.profile import completion_percent

ALERT_JOBS = 10
DIGEST_JOBS = 15
DIGEST_MIN = 60
INSTANT_GAP = timedelta(hours=1)
REMINDER_AFTER = timedelta(days=3)
REMINDER_GAP = timedelta(days=30)
REMINDER_MAX = 2
REMINDER_BELOW = 60


def _origin() -> str:
    return get_settings().FRONTEND_ORIGIN.rstrip("/")


def _period(frequency: str, now: datetime) -> str:
    if frequency == "weekly":
        year, week, _ = now.isocalendar()
        return f"{year}-W{week:02d}"
    if frequency == "daily":
        return now.date().isoformat()
    return now.strftime("%Y-%m-%dT%H:%M")


def _eligible(user: User) -> bool:
    return (
        user.email_verified_at is not None
        and user.status == UserStatus.active
        and "candidate" in user.role_names
    )


def _already_sent(db: Session, user_id) -> set:
    return set(db.scalars(select(NotificationJob.job_id).where(NotificationJob.user_id == user_id)))


def _job_item(job: Job, locale: str, match: int | None) -> dict:
    return {
        "title": job.title,
        "company": job.company.name,
        "location": job.location_text or "",
        "url": f"{_origin()}/{locale}/jobs/{job.slug}",
        "match": match,
    }


def _record_sent(db: Session, user_id, jobs: list[Job], note: EmailNotification) -> None:
    for job in jobs:
        db.execute(
            insert(NotificationJob)
            .values(user_id=user_id, job_id=job.id, notification_id=note.id)
            .on_conflict_do_nothing()
        )


def _view(db: Session, user: User) -> ProfileView | None:
    profile = db.scalar(select(CandidateProfile).where(CandidateProfile.user_id == user.id))
    return ProfileView.from_profile(profile) if profile else None


def _recent_instant(db: Session, user_id, now: datetime) -> bool:
    return bool(
        db.scalar(
            select(EmailNotification.id)
            .where(
                EmailNotification.user_id == user_id,
                EmailNotification.kind == "job_alert",
                EmailNotification.status.in_(("queued", "sent")),
                EmailNotification.created_at > now - INSTANT_GAP,
                EmailNotification.context["_frequency"].astext == "instant",
            )
            .limit(1)
        )
    )


def run_alerts(db: Session, frequency: str, now: datetime | None = None) -> int:
    now = now or datetime.now(UTC)
    queued = 0
    alerts = db.scalars(
        select(JobAlert).where(JobAlert.frequency == frequency).order_by(JobAlert.created_at)
    ).all()
    for alert in alerts:
        user = db.get(User, alert.user_id)
        if user is None or not _eligible(user):
            continue
        if frequency == "instant" and _recent_instant(db, user.id, now):
            continue  # one instant email per hour; this alert's jobs wait for the next run
        since = alert.last_run_at or alert.created_at
        params = JobSearchParams.model_validate(alert.query)
        stmt = (
            select(Job)
            .join(Company, Company.id == Job.company_id)
            .where(Job.published_at > since, Job.published_at <= now)
        )
        stmt = _apply_filters(stmt, params).order_by(Job.published_at.desc()).limit(200)
        sent = _already_sent(db, user.id)
        candidates = [j for j in db.scalars(stmt).unique() if j.id not in sent]
        view = _view(db, user) if alert.min_match else None
        picked: list[tuple[Job, int | None]] = []
        for job in candidates:
            result = score_job(view, job) if view else None
            if alert.min_match and (result is None or result.percent < alert.min_match):
                continue
            picked.append((job, result.percent if result else None))
            if len(picked) == ALERT_JOBS:
                break
        if not picked:
            alert.last_run_at = now
            continue
        locale = user.preferred_locale or "en"
        note = enqueue(
            db,
            user=user,
            kind="job_alert",
            context={
                "alert": alert.name,
                "count": str(len(picked)),
                "jobs": [_job_item(j, locale, m) for j, m in picked],
                "link": f"{_origin()}/{locale}/jobs?{urlencode(alert.query)}",
                "_frequency": frequency,
            },
            dedupe_key=f"alert:{alert.id}:{_period(frequency, now)}",
            scope=str(alert.id),
            now=now,
        )
        if note is None:
            continue  # held back (daily cap, suppression): the jobs stay unsent for next time
        _record_sent(db, user.id, [j for j, _ in picked], note)
        alert.last_run_at = now
        queued += 1
    db.flush()
    return queued


def run_digests(db: Session, period: str, now: datetime | None = None) -> int:
    now = now or datetime.now(UTC)
    window = timedelta(days=7 if period == "weekly" else 1)
    jobs = (
        db.scalars(
            select(Job)
            .where(
                Job.status.in_(PUBLIC_STATUSES),
                Job.published_at > now - window,
                Job.published_at <= now,
            )
            .order_by(Job.published_at.desc())
            .limit(2000)
        )
        .unique()
        .all()
    )
    queued = 0
    prefs = db.scalars(
        select(NotificationPreference).where(NotificationPreference.digest == period)
    )
    for pref in prefs.all():
        user = db.get(User, pref.user_id)
        if user is None or not _eligible(user):
            continue
        view = _view(db, user)
        if view is None:
            continue
        sent = _already_sent(db, user.id)
        scored = []
        for job in jobs:
            if job.id in sent:
                continue
            result = score_job(view, job)
            if result and result.percent >= DIGEST_MIN:
                scored.append((result.percent, job))
        scored.sort(key=lambda t: -t[0])
        picked = scored[:DIGEST_JOBS]
        if not picked:
            continue
        locale = user.preferred_locale or "en"
        note = enqueue(
            db,
            user=user,
            kind=f"digest_{period}",
            context={
                "count": str(len(picked)),
                "jobs": [_job_item(j, locale, p) for p, j in picked],
                "link": f"{_origin()}/{locale}/candidate/jobs",
            },
            dedupe_key=f"digest:{user.id}:{_period(period, now)}",
            scope="digest",
            now=now,
        )
        if note is None:
            continue
        _record_sent(db, user.id, [j for _, j in picked], note)
        queued += 1
    db.flush()
    return queued


def run_reminders(db: Session, now: datetime | None = None) -> int:
    now = now or datetime.now(UTC)
    queued = 0
    prefs = db.scalars(
        select(NotificationPreference).where(
            NotificationPreference.reminders.is_(True),
            NotificationPreference.reminders_sent < REMINDER_MAX,
        )
    ).all()
    for pref in prefs:
        if pref.last_reminder_at and now - pref.last_reminder_at < REMINDER_GAP:
            continue
        user = db.get(User, pref.user_id)
        if user is None or not _eligible(user) or now - user.email_verified_at < REMINDER_AFTER:
            continue
        profile = db.scalar(select(CandidateProfile).where(CandidateProfile.user_id == user.id))
        percent = completion_percent(profile, user) if profile else 0
        if percent >= REMINDER_BELOW:
            continue
        locale = user.preferred_locale or "en"
        note = enqueue(
            db,
            user=user,
            kind="profile_reminder",
            context={"percent": str(percent), "link": f"{_origin()}/{locale}/candidate/profile"},
            # The date lets a reminder held back today (daily cap) go out on a later day.
            dedupe_key=f"reminder:{user.id}:{pref.reminders_sent + 1}:{now.date().isoformat()}",
            scope="reminders",
            now=now,
        )
        if note is None:
            continue
        pref.reminders_sent += 1
        pref.last_reminder_at = now
        queued += 1
    db.flush()
    return queued
