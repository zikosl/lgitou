"""Counters with a time window, in Redis.

Used against abuse only. Plan limits live in PostgreSQL (accounts/quota.py).
"""

import os
from functools import lru_cache

import redis

from lguitou_api import config  # noqa: F401  (loads .env)

# A slow Redis counts as an absent one: a search must not wait for it.
TIMEOUT = 0.5
PREFIX = "lg:"


class LimiterUnavailable(Exception):
    """Redis did not answer. Each caller decides whether to open or close."""


class RedisLimiter:
    def __init__(self, client: redis.Redis, prefix: str = PREFIX):
        self.client = client
        self.prefix = prefix

    def hit(self, key: str, window_seconds: int) -> int:
        """Count one event. Return how many the current window holds."""
        name = f"{self.prefix}{key}:{window_seconds}"
        try:
            with self.client.pipeline(transaction=True) as pipe:
                pipe.incr(name)
                # The window starts with its first event.
                pipe.expire(name, window_seconds, nx=True)
                return int(pipe.execute()[0])
        except redis.RedisError as error:
            raise LimiterUnavailable(type(error).__name__) from None


@lru_cache(maxsize=1)
def default_limiter() -> RedisLimiter:
    """One connection pool per process. Nothing is contacted before the first use."""
    url = os.environ.get("REDIS_URL", "").strip()
    options = {"socket_timeout": TIMEOUT, "socket_connect_timeout": TIMEOUT}
    if url:
        return RedisLimiter(redis.Redis.from_url(url, **options))
    return RedisLimiter(
        redis.Redis(
            host="127.0.0.1",
            port=int(os.environ.get("REDIS_PORT") or 6379),
            password=os.environ.get("REDIS_PASSWORD") or None,
            **options,
        )
    )
