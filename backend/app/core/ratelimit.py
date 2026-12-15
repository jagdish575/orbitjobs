import logging

import redis

_log = logging.getLogger(__name__)


class RateLimiter:
    """Fixed-window counter in Redis. Fails open if Redis is unreachable, and logs it."""

    def __init__(self, client: redis.Redis, key: str, limit: int, window_s: int) -> None:
        self.client = client
        self.key = f"rl:{key}"
        self.limit = limit
        self.window_s = window_s

    def hit(self) -> bool:
        try:
            pipe = self.client.pipeline()
            pipe.incr(self.key)
            pipe.expire(self.key, self.window_s, nx=True)
            count, _ = pipe.execute()
        except redis.RedisError:
            _log.warning("rate limiter unavailable", extra={"context": {"key": self.key}})
            return True
        return int(count) <= self.limit

    def reset(self) -> None:
        try:
            self.client.delete(self.key)
        except redis.RedisError:
            pass
