"""AI provider layer. Swap providers without touching the pipeline."""

from ai_engine.euri import EuriProvider
from ai_engine.provider import (
    AiProvider,
    DbUsageStore,
    DisabledProvider,
    FakeProvider,
    MemoryUsageStore,
    Usage,
)


def get_provider(redis_client, settings=None, session_factory=None, budget=None) -> AiProvider:
    from app.core.config import get_settings
    from app.core.db import SessionLocal

    settings = settings or get_settings()
    if not settings.EURI_API_KEY:
        return DisabledProvider()
    return EuriProvider(
        settings,
        DbUsageStore(session_factory or SessionLocal),
        redis_client,
        budget=budget or (lambda: 8000),
    )


def get_resume_provider(redis_client, budget, settings=None, session_factory=None) -> AiProvider:
    """One attempt, 20 s, counted only against the reserved resume budget."""
    from app.core.config import get_settings
    from app.core.db import SessionLocal

    settings = settings or get_settings()
    if not settings.EURI_API_KEY:
        return DisabledProvider()
    return EuriProvider(
        settings,
        DbUsageStore(session_factory or SessionLocal),
        redis_client,
        budget=budget,
        budget_operation="resume_facts",
        timeout_s=20,
        max_attempts=1,
        max_tokens=1500,
    )


__all__ = [
    "get_resume_provider",
    "AiProvider",
    "DbUsageStore",
    "DisabledProvider",
    "EuriProvider",
    "FakeProvider",
    "MemoryUsageStore",
    "Usage",
    "get_provider",
]
