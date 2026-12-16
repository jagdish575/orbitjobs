"""Adding emails to the queue, with the rules that keep it from becoming spam."""

from datetime import UTC, datetime

from sqlalchemy import func, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from app.core.email import TRANSACTIONAL
from app.models import EmailNotification, EmailSuppression, User

DAILY_CAP = 4


def _day_start(now: datetime) -> datetime:
    return now.replace(hour=0, minute=0, second=0, microsecond=0)


def sent_today(db: Session, user_id, now: datetime | None = None) -> int:
    now = now or datetime.now(UTC)
    return (
        db.scalar(
            select(func.count())
            .select_from(EmailNotification)
            .where(
                EmailNotification.user_id == user_id,
                EmailNotification.transactional.is_(False),
                EmailNotification.status.in_(("queued", "sent")),
                EmailNotification.created_at >= _day_start(now),
            )
        )
        or 0
    )


def is_suppressed(db: Session, email: str) -> bool:
    return bool(db.scalar(select(EmailSuppression.id).where(EmailSuppression.email == email)))


def enqueue(
    db: Session,
    *,
    user: User,
    kind: str,
    context: dict,
    dedupe_key: str,
    transactional: bool | None = None,
    scope: str = "",
    locale: str | None = None,
    now: datetime | None = None,
) -> EmailNotification | None:
    """Queue one email. Returns the queued row, or None when it was deduplicated or held back
    (unverified address, suppressed address, daily cap): held-back rows are kept with their
    reason as status, so the same period's email is not tried again."""
    now = now or datetime.now(UTC)
    transactional = kind in TRANSACTIONAL if transactional is None else transactional
    status = "queued"
    if not transactional:
        if user.email_verified_at is None or sent_today(db, user.id, now) >= DAILY_CAP:
            status = "skipped"
        elif is_suppressed(db, user.email):
            status = "suppressed"
    row = db.execute(
        insert(EmailNotification)
        .values(
            user_id=user.id,
            email=user.email,
            kind=kind,
            locale=locale or user.preferred_locale or "en",
            context={**context, "_scope": scope, "_name": user.full_name},
            dedupe_key=dedupe_key,
            transactional=transactional,
            status=status,
            scheduled_for=now,
            created_at=now,
        )
        .on_conflict_do_nothing(index_elements=["dedupe_key"])
        .returning(EmailNotification.id)
    ).scalar()
    if row is None or status != "queued":
        return None
    return db.get(EmailNotification, row)
