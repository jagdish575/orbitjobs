from dataclasses import dataclass, field
from datetime import UTC, datetime
from decimal import Decimal
from typing import Protocol

from pydantic import BaseModel


@dataclass
class Usage:
    provider: str
    model: str
    operation: str
    status: str
    prompt_tokens: int = 0
    completion_tokens: int = 0
    cost_usd: Decimal = Decimal(0)
    latency_ms: int = 0


# Operations with their own reserved budget. Everything else (discovery) shares the main
# budget and never counts these, so neither side can use up the other's share.
RESERVED_OPERATIONS = ("resume_facts",)


class UsageStore(Protocol):
    def add(self, usage: Usage) -> None: ...
    def tokens_today(self, operation: str | None = None) -> int: ...


@dataclass
class MemoryUsageStore:
    items: list[Usage] = field(default_factory=list)

    def add(self, usage: Usage) -> None:
        self.items.append(usage)

    def tokens_today(self, operation: str | None = None) -> int:
        return sum(
            u.prompt_tokens + u.completion_tokens
            for u in self.items
            if (u.operation == operation if operation else u.operation not in RESERVED_OPERATIONS)
        )


class DbUsageStore:
    """Writes usage in its own short transaction so it survives a rolled-back caller."""

    def __init__(self, session_factory) -> None:
        self.session_factory = session_factory

    def add(self, usage: Usage) -> None:
        from app.models import AiUsage

        with self.session_factory() as db:
            db.add(AiUsage(**usage.__dict__))
            db.commit()

    def tokens_today(self, operation: str | None = None) -> int:
        from sqlalchemy import func, select

        from app.models import AiUsage

        start = datetime.now(UTC).replace(hour=0, minute=0, second=0, microsecond=0)
        scope = (
            AiUsage.operation == operation
            if operation
            else AiUsage.operation.not_in(RESERVED_OPERATIONS)
        )
        with self.session_factory() as db:
            total = db.scalar(
                select(
                    func.coalesce(func.sum(AiUsage.prompt_tokens + AiUsage.completion_tokens), 0)
                ).where(AiUsage.created_at >= start, scope)
            )
        return int(total or 0)


class AiProvider(Protocol):
    name: str

    def complete_json(
        self, operation: str, system: str, user: str, schema: type[BaseModel]
    ) -> BaseModel | None: ...

    def health(self) -> dict: ...


class DisabledProvider:
    """Used when no API key is configured: AI steps are skipped, nothing is faked."""

    name = "disabled"

    def complete_json(self, operation, system, user, schema):
        return None

    def embed(self, texts):
        return None

    def health(self) -> dict:
        return {"provider": "euri", "status": "not_configured"}


class FakeProvider:
    """Test double: returns queued dicts (validated leniently) or raises queued exceptions."""

    name = "fake"

    def __init__(self, responses: list) -> None:
        self.responses = list(responses)
        self.calls: list[tuple[str, str]] = []

    def complete_json(self, operation, system, user, schema):
        self.calls.append((system, user))
        if not self.responses:
            return None
        item = self.responses.pop(0)
        if isinstance(item, Exception):
            raise item
        return None if item is None else schema.lenient(item)

    def embed(self, texts):
        return None

    def health(self) -> dict:
        return {"provider": "fake", "status": "ok"}
