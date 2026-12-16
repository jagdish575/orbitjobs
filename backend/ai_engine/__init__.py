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


__all__ = [
    "AiProvider",
    "DbUsageStore",
    "DisabledProvider",
    "EuriProvider",
    "FakeProvider",
    "MemoryUsageStore",
    "Usage",
    "get_provider",
]
