"""Shared plumbing for tasks: sessions, Redis, the run lock and the stop/pause signal.
Kept separate from the task definitions so tests can swap these pieces out."""

import uuid
from contextlib import contextmanager

from sqlalchemy import select

from agents.net import PacedFetch, fetch_json, safe_fetch
from app.core.db import SessionLocal
from app.core.redis import get_redis

LOCK_KEY = "lock:discovery"
CANCEL_KEY = "agent:cancel"
HEARTBEAT_KEY = "worker:heartbeat"
LOCK_TTL_S = 4 * 3600  # longer than the task's hard time limit (3 h)

# One request per host per second, across feeds and apply-link checks.
fetch = PacedFetch(fetch_json)
verify_fetch = PacedFetch(safe_fetch)


@contextmanager
def get_session():
    session = SessionLocal()
    try:
        yield session
    finally:
        session.close()


def get_redis_client():
    return get_redis()


def agent_state() -> str:
    from app.models import AgentConfiguration

    with get_session() as db:
        return str(db.scalar(select(AgentConfiguration.state).where(AgentConfiguration.id == 1)))


def should_continue() -> bool:
    """Checked between sources and records: a pause, stop or cancel takes effect at the next
    record boundary, never in the middle of writing a job."""
    if get_redis_client().exists(CANCEL_KEY):
        return False
    return agent_state() == "running"


@contextmanager
def discovery_lock():
    client = get_redis_client()
    token = uuid.uuid4().hex
    acquired = bool(client.set(LOCK_KEY, token, nx=True, ex=LOCK_TTL_S))
    try:
        yield acquired
    finally:
        if acquired and client.get(LOCK_KEY) == token:
            client.delete(LOCK_KEY)
