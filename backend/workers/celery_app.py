from celery import Celery
from celery.schedules import crontab

from app.core.config import get_settings

settings = get_settings()


def tls_options(url: str) -> dict:
    """Hosted Redis (e.g. Upstash) uses rediss:// and Celery needs the TLS settings spelled out."""
    if not url.startswith("rediss://"):
        return {}
    import ssl

    tls = {"ssl_cert_reqs": ssl.CERT_REQUIRED}
    return {"broker_use_ssl": tls, "redis_backend_use_ssl": tls}


celery_app = Celery(
    "joborbit", broker=settings.REDIS_URL, backend=settings.REDIS_URL, include=["workers.tasks"]
)
celery_app.conf.update(**tls_options(settings.REDIS_URL))
celery_app.conf.update(
    task_acks_late=True,  # a task killed mid-way is redelivered, not lost
    task_reject_on_worker_lost=True,
    worker_prefetch_multiplier=1,
    task_time_limit=3 * 3600,
    task_soft_time_limit=2 * 3600,
    # acks_late on Redis: an unacknowledged task is redelivered after this, so it must be
    # longer than any run may last, or a second copy starts beside the first.
    broker_transport_options={"visibility_timeout": 4 * 3600},
    timezone="UTC",
    beat_schedule={
        "discovery-tick": {"task": "workers.tasks.discovery_tick", "schedule": 15 * 60},
        "publish": {"task": "workers.tasks.publish_task", "schedule": 30 * 60},
        "verify": {"task": "workers.tasks.verify_task", "schedule": 60 * 60},
        "heartbeat": {"task": "workers.tasks.heartbeat", "schedule": 60},
        # Phase 3: email. Times are UTC.
        "send-emails": {"task": "workers.tasks.send_queued_emails_task", "schedule": 60},
        "alerts-instant": {"task": "workers.tasks.alerts_instant_task", "schedule": 15 * 60},
        "alerts-daily": {
            "task": "workers.tasks.alerts_daily_task",
            "schedule": crontab(hour=7, minute=0),
        },
        "alerts-weekly": {
            "task": "workers.tasks.alerts_weekly_task",
            "schedule": crontab(hour=7, minute=0, day_of_week=1),
        },
        "digest-daily": {
            "task": "workers.tasks.digest_daily_task",
            "schedule": crontab(hour=7, minute=0),
        },
        "digest-weekly": {
            "task": "workers.tasks.digest_weekly_task",
            "schedule": crontab(hour=7, minute=0, day_of_week=1),
        },
        "reminders": {"task": "workers.tasks.reminders_task", "schedule": crontab(minute=20)},
        "wipe-resume-text": {
            "task": "workers.tasks.wipe_resume_text_task",
            "schedule": crontab(hour=3, minute=0),
        },
        "expire-employer-jobs": {
            "task": "workers.tasks.expire_employer_jobs_task",
            "schedule": crontab(hour=2, minute=30),
        },
        "tag-job-skills": {
            "task": "workers.tasks.tag_job_skills_task",
            "schedule": crontab(hour=4, minute=0),
        },
    },
)
