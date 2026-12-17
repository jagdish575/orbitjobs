"""Sending queued emails. Every attempt is logged. Temporary failures are retried after 1, 5
and 30 minutes; a permanent recipient rejection (550/551/553) stops non-transactional mail to
that address for good. Provider bounce webhooks are not built (email is SMTP configuration only)."""

import smtplib
import time
from collections.abc import Callable
from datetime import UTC, datetime, timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.email import OutgoingEmail, render, smtp_transport
from app.models import EmailDeliveryLog, EmailNotification, EmailSuppression
from app.notifications.queue import is_suppressed
from app.notifications.tokens import make_token

RETRY_AFTER = (timedelta(minutes=1), timedelta(minutes=5), timedelta(minutes=30))
PERMANENT = {550, 551, 553}

Transport = Callable[[OutgoingEmail], None]


def _base() -> str:
    s = get_settings()
    return (s.EMAIL_UNSUBSCRIBE_BASE or s.FRONTEND_ORIGIN).rstrip("/")


def build(note: EmailNotification) -> OutgoingEmail:
    context = {k: v for k, v in note.context.items() if not k.startswith("_")}
    context.setdefault("name", note.context.get("_name") or "")
    base = _base()
    headers: dict[str, str] = {}
    if not note.transactional and note.user_id:
        token = make_token(note.user_id, note.kind, note.context.get("_scope", ""))
        one_click = f"{base}/api/email/unsubscribe?token={token}"
        context["unsubscribe_url"] = f"{base}/{note.locale}/email/unsubscribe?token={token}"
        context["preferences_url"] = f"{base}/{note.locale}/candidate/settings"
        headers = {
            "List-Unsubscribe": f"<{one_click}>",
            "List-Unsubscribe-Post": "List-Unsubscribe=One-Click",
        }
    mail = render(note.kind, note.locale, context)
    mail.to = note.email
    mail.headers = headers
    return mail


def _outcome(error: Exception) -> tuple[int | None, str, bool]:
    """(smtp code, short message, permanent?)"""
    if isinstance(error, smtplib.SMTPRecipientsRefused):
        code, message = next(iter(error.recipients.values()))
        return (
            code,
            message.decode("utf-8", "replace") if isinstance(message, bytes) else str(message),
            True,
        )
    if isinstance(error, smtplib.SMTPResponseException):
        message = error.smtp_error
        text = message.decode("utf-8", "replace") if isinstance(message, bytes) else str(message)
        return error.smtp_code, text, error.smtp_code >= 500
    return None, type(error).__name__, False


def send_one(db: Session, note: EmailNotification, transport: Transport, now: datetime) -> bool:
    if not note.transactional and is_suppressed(db, note.email):
        note.status = "suppressed"
        return False
    started = time.monotonic()
    note.attempts += 1
    try:
        transport(build(note))
    except Exception as error:  # noqa: BLE001 - one email's failure must not touch the others
        code, message, permanent = _outcome(error)
        if not isinstance(error, OSError | smtplib.SMTPException):
            permanent = True  # a rendering or data bug: retrying would fail the same way
        latency = int((time.monotonic() - started) * 1000)
        db.add(
            EmailDeliveryLog(
                notification_id=note.id, smtp_code=code, message=message[:300], latency_ms=latency
            )
        )
        note.last_error = f"{code or ''} {message}".strip()[:300]
        if permanent or note.attempts > len(RETRY_AFTER):
            note.status = "failed"
            if code in PERMANENT and not is_suppressed(db, note.email):
                db.add(EmailSuppression(email=note.email, reason=note.last_error))
        else:
            note.scheduled_for = now + RETRY_AFTER[note.attempts - 1]
        return False
    db.add(
        EmailDeliveryLog(
            notification_id=note.id,
            smtp_code=250,
            message="accepted",
            latency_ms=int((time.monotonic() - started) * 1000),
        )
    )
    note.status, note.sent_at, note.last_error = "sent", now, None
    return True


def send_due(
    db: Session,
    transport: Transport = smtp_transport,
    now: datetime | None = None,
    batch: int = 100,
) -> int:
    """Send due emails one at a time: claim one row (FOR UPDATE SKIP LOCKED), send it, commit.
    An email already handed to SMTP is therefore never sent again because something later
    failed, and two workers never claim the same row."""
    now = now or datetime.now(UTC)
    sent = 0
    for _ in range(batch):
        note = db.scalar(
            select(EmailNotification)
            .where(EmailNotification.status == "queued", EmailNotification.scheduled_for <= now)
            .order_by(EmailNotification.scheduled_for)
            .limit(1)
            .with_for_update(skip_locked=True)
        )
        if note is None:
            break
        sent += send_one(db, note, transport, now)
        db.commit()
    return sent
