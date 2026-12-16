from celery import Celery

from app.core.config import get_settings

settings = get_settings()

celery_app = Celery(
    "joborbit", broker=settings.REDIS_URL, backend=settings.REDIS_URL, include=["workers.tasks"]
)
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
    },
)
