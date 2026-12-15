import json
import logging

import redis
from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.auth import _link
from app.api.deps import rate_limit
from app.core.config import get_settings
from app.core.db import get_db
from app.core.email import EmailSender, get_email_sender
from app.core.redis import get_redis
from app.core.security import hash_token, new_token
from app.models import ContactMessage, NewsletterSubscriber
from app.schemas.auth import TokenIn
from app.schemas.job import StatsOut
from app.schemas.misc import ContactIn, NewsletterIn
from app.services import job_search
from app.services.auth import now

router = APIRouter(tags=["public"])
_log = logging.getLogger(__name__)
STATS_KEY = "cache:stats:v1"


@router.get("/stats", response_model=StatsOut)
def stats(db: Session = Depends(get_db), r: redis.Redis = Depends(get_redis)) -> StatsOut:
    try:
        cached = r.get(STATS_KEY)
        if cached:
            return StatsOut.model_validate(json.loads(cached))
    except redis.RedisError:
        _log.warning("stats cache unavailable")
    result = job_search.stats(db)
    try:
        r.set(STATS_KEY, result.model_dump_json(), ex=60)
    except redis.RedisError:
        pass
    return result


@router.post(
    "/newsletter", status_code=202, dependencies=[Depends(rate_limit("newsletter", 5, 3600))]
)
def subscribe(
    body: NewsletterIn,
    background: BackgroundTasks,
    db: Session = Depends(get_db),
    mailer: EmailSender = Depends(get_email_sender),
) -> dict[str, str]:
    sub = db.scalar(select(NewsletterSubscriber).where(NewsletterSubscriber.email == body.email))
    if sub is not None and sub.confirmed_at is not None and sub.unsubscribed_at is None:
        return {"status": "accepted"}
    raw, hashed = new_token()
    if sub is None:
        sub = NewsletterSubscriber(email=body.email, locale=body.locale)
        db.add(sub)
    sub.locale, sub.confirm_token_hash, sub.unsubscribed_at = body.locale, hashed, None
    db.commit()
    background.add_task(
        mailer.send,
        body.email,
        "newsletter_confirm",
        body.locale,
        {"link": _link("newsletter/confirm", body.locale, raw)},
    )
    return {"status": "accepted"}


@router.post("/newsletter/confirm")
def confirm_subscription(body: TokenIn, db: Session = Depends(get_db)) -> dict[str, str]:
    sub = db.scalar(
        select(NewsletterSubscriber).where(
            NewsletterSubscriber.confirm_token_hash == hash_token(body.token)
        )
    )
    if sub is None:
        raise HTTPException(
            400, detail={"code": "invalid_token", "message": "This link is invalid or has expired."}
        )
    sub.confirmed_at, sub.confirm_token_hash = now(), None
    db.commit()
    return {"status": "confirmed"}


@router.post("/contact", status_code=202, dependencies=[Depends(rate_limit("contact", 3, 3600))])
def contact(
    body: ContactIn,
    background: BackgroundTasks,
    db: Session = Depends(get_db),
    mailer: EmailSender = Depends(get_email_sender),
) -> dict[str, str]:
    if body.website:
        return {"status": "accepted"}
    db.add(
        ContactMessage(name=body.name, email=body.email, subject=body.subject, message=body.message)
    )
    db.commit()
    inbox = get_settings().CONTACT_INBOX
    if inbox:
        background.add_task(
            mailer.send,
            inbox,
            "contact_received",
            "en",
            {
                "name": body.name,
                "email": body.email,
                "subject": body.subject,
                "message": body.message,
            },
        )
    return {"status": "accepted"}
