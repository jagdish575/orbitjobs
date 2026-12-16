"""EURI (Euron) provider. OpenAI-compatible API, documented at docs.euri.ai:
POST {base}/chat/completions and {base}/embeddings, `Authorization: Bearer <key>`.
Errors: 401 bad key, 403 daily quota/wallet, 429 rate limited, 5xx upstream."""

import json
import random
import time
from collections.abc import Callable
from datetime import UTC, datetime, timedelta
from decimal import Decimal

import httpx
import redis
from pydantic import BaseModel

from ai_engine.provider import Usage, UsageStore

FAILURES_TO_PAUSE = 3


class EuriProvider:
    name = "euri"

    def __init__(
        self,
        settings,
        store: UsageStore,
        redis_client: redis.Redis,
        sleep: Callable[[float], None] = time.sleep,
        budget: Callable[[], int] = lambda: 8000,
        transport: httpx.BaseTransport | None = None,
        budget_operation: str | None = None,
        timeout_s: float | None = None,
        max_attempts: int | None = None,
        max_tokens: int = 300,
    ) -> None:
        self.settings = settings
        self.store = store
        self.redis = redis_client
        self.sleep = sleep
        self.budget = budget
        self.base = settings.EURI_BASE_URL.rstrip("/")
        self.transport = transport
        self.budget_operation = budget_operation  # None: the shared (discovery) budget
        self.timeout_s = timeout_s or settings.EURI_TIMEOUT_S
        self.max_attempts = max_attempts or settings.EURI_MAX_RETRIES
        self.max_tokens = max_tokens
        # Consecutive calls that failed after every retry. A provider lives for one run, so
        # after FAILURES_TO_PAUSE the run stops waiting on an unreachable API (each failed
        # call costs up to timeout x retries) and finishes with rule-based fields.
        self._failures = 0

    # -- helpers ------------------------------------------------------------------------------
    def _quota_key(self) -> str:
        return f"ai:euri:quota:{datetime.now(UTC):%Y-%m-%d}"

    def _quota_blocked(self) -> bool:
        try:
            return bool(self.redis.exists(self._quota_key()))
        except redis.RedisError:
            return False

    def _block_until_tomorrow(self) -> None:
        now = datetime.now(UTC)
        tomorrow = (now + timedelta(days=1)).replace(hour=0, minute=0, second=0, microsecond=0)
        try:
            self.redis.set(self._quota_key(), 1, ex=max(60, int((tomorrow - now).total_seconds())))
        except redis.RedisError:
            pass

    def _record(
        self, operation: str, status: str, started: float, usage: dict | None = None
    ) -> None:
        usage = usage or {}
        prompt, completion = (
            int(usage.get("prompt_tokens") or 0),
            int(usage.get("completion_tokens") or 0),
        )
        cost = (
            Decimal(str(self.settings.EURI_PRICE_IN_PER_1K)) * prompt
            + Decimal(str(self.settings.EURI_PRICE_OUT_PER_1K)) * completion
        ) / 1000
        self.store.add(
            Usage(
                provider="euri",
                model=self.settings.EURI_MODEL,
                operation=operation,
                status=status,
                prompt_tokens=prompt,
                completion_tokens=completion,
                cost_usd=cost.quantize(Decimal("0.000001")),
                latency_ms=int((time.monotonic() - started) * 1000),
            )
        )

    def _backoff(self, attempt: int) -> None:
        self.sleep(0.5 * (2**attempt) + random.uniform(0, 0.25))  # noqa: S311 (jitter, not crypto)

    @staticmethod
    def _content(body: dict) -> str:
        content = body["choices"][0]["message"]["content"]
        if isinstance(content, list):  # some upstream models return content parts
            content = "".join(part.get("text", "") for part in content if isinstance(part, dict))
        return str(content)

    # -- API ----------------------------------------------------------------------------------
    def complete_json(
        self, operation: str, system: str, user: str, schema: type[BaseModel]
    ) -> BaseModel | None:
        started = time.monotonic()
        if self._failures >= FAILURES_TO_PAUSE:
            self._record(operation, "circuit_open", started)
            return None
        if self._quota_blocked():
            self._record(operation, "quota", started)
            return None
        if self.store.tokens_today(self.budget_operation) >= self.budget():
            self._record(operation, "budget", started)
            return None
        payload = {
            "model": self.settings.EURI_MODEL,
            "messages": [{"role": "system", "content": system}, {"role": "user", "content": user}],
            "temperature": 0,
            "max_tokens": self.max_tokens,
            "response_format": {"type": "json_object"},
        }
        headers = {"Authorization": f"Bearer {self.settings.EURI_API_KEY}"}
        with httpx.Client(timeout=self.timeout_s, transport=self.transport) as client:
            for attempt in range(self.max_attempts):
                started = time.monotonic()
                try:
                    response = client.post(
                        f"{self.base}/chat/completions", json=payload, headers=headers
                    )
                except httpx.TimeoutException:
                    self._record(operation, "error", started)
                    self._backoff(attempt)
                    continue
                except httpx.HTTPError:
                    self._record(operation, "error", started)
                    self._backoff(attempt)
                    continue
                if response.status_code == 401:
                    self._record(operation, "disabled", started)
                    return None
                if response.status_code == 403:
                    self._block_until_tomorrow()
                    self._record(operation, "quota", started)
                    return None
                if response.status_code == 429:
                    self._record(operation, "rate_limited", started)
                    self._backoff(attempt)
                    continue
                if response.status_code >= 500:
                    self._record(operation, "error", started)
                    self._backoff(attempt)
                    continue
                if response.status_code >= 400:
                    self._record(operation, "error", started)
                    return None
                body = None
                try:
                    body = response.json()
                    data = json.loads(self._content(body))
                except (ValueError, KeyError, IndexError, TypeError):
                    self._record(
                        operation,
                        "invalid_output",
                        started,
                        body if isinstance(body, dict) else None,
                    )
                    return None
                self._record(operation, "ok", started, body.get("usage"))
                self._failures = 0
                return (
                    schema.lenient(data)
                    if hasattr(schema, "lenient")
                    else schema.model_validate(data)
                )
        self._failures += 1
        return None

    def embed(self, texts: list[str]) -> list[list[float]] | None:
        started = time.monotonic()
        if self._failures >= FAILURES_TO_PAUSE:
            return None
        if self._quota_blocked() or self.store.tokens_today(self.budget_operation) >= self.budget():
            return None
        try:
            with httpx.Client(
                timeout=self.settings.EURI_TIMEOUT_S, transport=self.transport
            ) as client:
                response = client.post(
                    f"{self.base}/embeddings",
                    json={"model": self.settings.EURI_EMBED_MODEL, "input": texts},
                    headers={"Authorization": f"Bearer {self.settings.EURI_API_KEY}"},
                )
        except httpx.HTTPError:
            self._record("embed", "error", started)
            self._failures += 1
            return None
        if response.status_code == 403:
            self._block_until_tomorrow()
            self._record("embed", "quota", started)
            return None
        if response.status_code != 200:
            self._record("embed", "error", started)
            return None
        try:
            body = response.json()
            vectors = [list(map(float, item["embedding"])) for item in body["data"]]
        except (ValueError, KeyError, TypeError, IndexError):
            self._record("embed", "invalid_output", started)
            return None
        self._record("embed", "ok", started, body.get("usage"))
        return vectors

    def health(self) -> dict:
        try:
            with httpx.Client(timeout=10, transport=self.transport) as client:
                response = client.get(
                    f"{self.base}/models",
                    headers={"Authorization": f"Bearer {self.settings.EURI_API_KEY}"},
                )
            status = "ok" if response.status_code == 200 else f"http_{response.status_code}"
        except httpx.HTTPError as err:
            status = f"error: {type(err).__name__}"
        return {
            "provider": "euri",
            "status": status,
            "model": self.settings.EURI_MODEL,
            "quota_exhausted_today": self._quota_blocked(),
        }
