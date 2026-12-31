"""Admin email views, system health and the audit log. Read-only apart from lifting a
suppression and changing a person's email preferences, both audited by the routes."""

import os
import time
import uuid
from datetime import UTC, date, datetime, timedelta

import redis
from sqlalchemy import func, or_, select, text
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.email import TEMPLATES, render
from app.models import (
    AgentLog,
    AuditLog,
    Company,
    EmailNotification,
    EmailSuppression,
    Job,
    User,
)
from app.resume import clamav

HEARTBEAT_STALE_S = 180
STORAGE_FILE_CAP = 200_000

# Sample values for template previews. They include markup so the preview shows it escaped.
SAMPLE = {
    "name": "Ana <b>Example</b>",
    "link": "https://example.com/en/link?token=sample",
    "login_link": "https://example.com/en/login",
    "reset_link": "https://example.com/en/reset-password?token=sample",
    "alert": "Python developer",
    "count": "2",
    "percent": "80",
    "company": "Acme <script>alert(1)</script>",
    "inviter": "Ravi Kumar",
    "note": "The website does not match the company name.",
    "jobs": [
        {
            "title": "Senior Python Developer",
            "company": "Acme",
            "location": "Berlin, Germany",
            "url": "https://example.com/en/jobs/sample",
            "match": 82,
        }
    ],
    "unsubscribe_url": "https://example.com/en/email/unsubscribe?token=sample",
    "preferences_url": "https://example.com/en/candidate/alerts",
}


def _like(q: str) -> str:
    return "%" + q.replace("\\", "\\\\").replace("%", r"\%").replace("_", r"\_") + "%"


def _page(db: Session, stmt, order, page: int, size: int):
    total = db.scalar(select(func.count()).select_from(stmt.subquery())) or 0
    rows = db.scalars(stmt.order_by(*order).offset((page - 1) * size).limit(size)).all()
    return rows, total


def notifications(db, *, kind, status, email, page, size):
    stmt = select(EmailNotification)
    if kind:
        stmt = stmt.where(EmailNotification.kind == kind)
    if status:
        stmt = stmt.where(EmailNotification.status == status)
    if email:
        stmt = stmt.where(EmailNotification.email.ilike(_like(email), escape="\\"))
    rows, total = _page(
        db, stmt, (EmailNotification.created_at.desc(), EmailNotification.id), page, size
    )
    items = [
        {
            "id": str(n.id),
            "email": n.email,
            "kind": n.kind,
            "locale": n.locale,
            "status": n.status,
            "transactional": n.transactional,
            "attempts": n.attempts,
            "last_error": n.last_error,
            "created_at": n.created_at,
            "sent_at": n.sent_at,
        }
        for n in rows
    ]
    return items, total


def suppressions(db, *, email, page, size):
    stmt = select(EmailSuppression)
    if email:
        stmt = stmt.where(EmailSuppression.email.ilike(_like(email), escape="\\"))
    rows, total = _page(
        db, stmt, (EmailSuppression.created_at.desc(), EmailSuppression.id), page, size
    )
    return [
        {"id": str(s.id), "email": s.email, "reason": s.reason, "created_at": s.created_at}
        for s in rows
    ], total


def template_list() -> list[dict]:
    from app.core.email import TRANSACTIONAL

    return [{"kind": k, "transactional": k in TRANSACTIONAL} for k in sorted(TEMPLATES)]


def preview(kind: str, locale: str) -> dict:
    mail = render(kind, locale, SAMPLE)
    return {
        "kind": kind,
        "locale": locale,
        "subject": mail.subject,
        "html": mail.html,
        "text": mail.text,
    }


def _dir_bytes(root: str) -> int | None:
    if not os.path.isdir(root):
        return None
    total, seen = 0, 0
    for path, _dirs, files in os.walk(root):
        for name in files:
            seen += 1
            if seen > STORAGE_FILE_CAP:
                return total
            try:
                total += os.path.getsize(os.path.join(path, name))
            except OSError:
                continue
    return total


def system(db: Session, r: redis.Redis) -> dict:
    from workers.runtime import HEARTBEAT_KEY

    settings = get_settings()
    out: dict = {}
    try:
        db.execute(text("SELECT 1"))
        out["database"] = {
            "status": "ok",
            "size_bytes": db.scalar(text("SELECT pg_database_size(current_database())")),
            "tables": {
                "users": db.scalar(select(func.count()).select_from(User)),
                "companies": db.scalar(select(func.count()).select_from(Company)),
                "jobs": db.scalar(select(func.count()).select_from(Job)),
                "email_notifications": db.scalar(
                    select(func.count()).select_from(EmailNotification)
                ),
                "audit_log": db.scalar(select(func.count()).select_from(AuditLog)),
            },
        }
    except Exception:  # noqa: BLE001 - the page reports the failure instead of failing
        out["database"] = {"status": "down"}
    try:
        r.ping()
        memory = r.info("memory")
        beat = r.get(HEARTBEAT_KEY)
        queue = r.llen("celery")
        out["redis"] = {"status": "ok", "used_memory_bytes": memory.get("used_memory")}
        if beat is None:
            out["worker"] = {"status": "missing", "last_seen_s": None}
        else:
            age = int(time.time()) - int(beat)
            out["worker"] = {
                "status": "ok" if age <= HEARTBEAT_STALE_S else "stale",
                "last_seen_s": age,
            }
        out["queues"] = {"celery": queue}
    except redis.RedisError:
        out["redis"] = {"status": "down"}
        out["worker"] = {"status": "unknown", "last_seen_s": None}
        out["queues"] = {"celery": None}
    out["queues"]["emails_queued"] = db.scalar(
        select(func.count())
        .select_from(EmailNotification)
        .where(EmailNotification.status == "queued")
    )
    if settings.CLAMAV_HOST:
        up = clamav.ping(settings.CLAMAV_HOST, settings.CLAMAV_PORT)
        out["clamav"] = {"status": "up" if up else "down"}
    else:
        out["clamav"] = {"status": "off", "scan_required": settings.RESUME_SCAN_REQUIRED}
    # Whether mail is set up, never the credentials.
    out["smtp"] = {
        "configured": bool(settings.SMTP_HOST),
        "host": settings.SMTP_HOST,
        "port": settings.SMTP_PORT,
        "uses_login": bool(settings.SMTP_USER),
        "tls": settings.SMTP_USE_TLS,
    }
    out["storage"] = {
        "media_bytes": _dir_bytes(settings.MEDIA_ROOT),
        "resume_bytes": _dir_bytes(settings.RESUME_ROOT),
    }
    since = datetime.now(UTC) - timedelta(days=7)
    agent_errors = db.scalars(
        select(AgentLog)
        .where(AgentLog.level == "error", AgentLog.created_at >= since)
        .order_by(AgentLog.created_at.desc())
        .limit(20)
    ).all()
    failed_mail = db.scalars(
        select(EmailNotification)
        .where(EmailNotification.status == "failed", EmailNotification.created_at >= since)
        .order_by(EmailNotification.created_at.desc())
        .limit(20)
    ).all()
    out["recent_errors"] = {
        "agent": [{"message": e.message[:300], "created_at": e.created_at} for e in agent_errors],
        "email": [
            {"kind": n.kind, "last_error": n.last_error, "created_at": n.created_at}
            for n in failed_mail
        ],
    }
    return out


def audit_log(
    db: Session,
    *,
    actor: str | None,
    action: str | None,
    target_type: str | None,
    target_id: str | None,
    date_from: date | None,
    date_to: date | None,
    page: int,
    size: int,
) -> tuple[list[dict], int]:
    stmt = select(AuditLog, User.email).outerjoin(User, User.id == AuditLog.actor_id)
    if actor:
        try:
            stmt = stmt.where(AuditLog.actor_id == uuid.UUID(actor))
        except ValueError:
            stmt = stmt.where(User.email == actor.strip().lower())
    if action:
        stmt = stmt.where(or_(AuditLog.action == action, AuditLog.action.like(f"{action}.%")))
    if target_type:
        stmt = stmt.where(AuditLog.target_type == target_type)
    if target_id:
        stmt = stmt.where(AuditLog.target_id == target_id)
    if date_from:
        stmt = stmt.where(
            AuditLog.created_at >= datetime.combine(date_from, datetime.min.time(), tzinfo=UTC)
        )
    if date_to:
        end = datetime.combine(date_to + timedelta(days=1), datetime.min.time(), tzinfo=UTC)
        stmt = stmt.where(AuditLog.created_at < end)
    total = db.scalar(select(func.count()).select_from(stmt.subquery())) or 0
    rows = db.execute(
        stmt.order_by(AuditLog.created_at.desc(), AuditLog.id).offset((page - 1) * size).limit(size)
    ).all()
    return [
        {
            "id": str(a.id),
            "action": a.action,
            "actor_id": str(a.actor_id) if a.actor_id else None,
            "actor_email": email,
            "target_type": a.target_type,
            "target_id": a.target_id,
            "details": a.details,
            "ip": str(a.ip) if a.ip else None,
            "created_at": a.created_at,
        }
        for a, email in rows
    ], total
