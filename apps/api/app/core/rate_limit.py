"""Fixed-window rate limiters.

`InMemoryRateLimiter` is correct for a single API process. `RedisRateLimiter` shares
counts across replicas and is used whenever `COMPRESSO_REDIS_URL` is set (required for
more than one replica in production).
"""

from __future__ import annotations

import time
from dataclasses import dataclass, field
from typing import Protocol

import structlog
from redis.asyncio import Redis
from redis.exceptions import RedisError

log = structlog.get_logger()


class RateLimiter(Protocol):
    limit: int
    window_seconds: int

    async def hit(self, key: str) -> bool:
        """Record one attempt. Returns False when the limit is exceeded."""
        ...

    async def reset(self, key: str) -> None: ...


@dataclass
class InMemoryRateLimiter:
    limit: int
    window_seconds: int
    _windows: dict[str, tuple[float, int]] = field(default_factory=dict)

    async def hit(self, key: str) -> bool:
        now = time.monotonic()
        start, count = self._windows.get(key, (now, 0))
        if now - start >= self.window_seconds:
            start, count = now, 0
        count += 1
        self._windows[key] = (start, count)
        if len(self._windows) > 50_000:
            self._evict(now)
        return count <= self.limit

    async def reset(self, key: str) -> None:
        self._windows.pop(key, None)

    def _evict(self, now: float) -> None:
        expired = [k for k, (s, _) in self._windows.items() if now - s >= self.window_seconds]
        for k in expired:
            del self._windows[k]


@dataclass
class RedisRateLimiter:
    """INCR on a key per window; the first hit sets the expiry.

    If Redis is unreachable the request is allowed and the failure is logged: rate
    limiting protects capacity, and failing closed would turn a cache outage into a
    full outage. Monthly quotas (metering) are enforced in the database and are not
    affected.
    """

    redis: Redis
    name: str
    limit: int
    window_seconds: int

    def _key(self, key: str) -> str:
        window = int(time.time() // self.window_seconds)
        return f"compresso:rl:{self.name}:{key}:{window}"

    async def hit(self, key: str) -> bool:
        k = self._key(key)
        try:
            async with self.redis.pipeline(transaction=True) as pipe:
                pipe.incr(k)
                pipe.expire(k, self.window_seconds + 1, nx=True)
                count, _ = await pipe.execute()
        except RedisError:
            log.warning("rate_limit_redis_unavailable", limiter=self.name)
            return True
        return int(count) <= self.limit

    async def reset(self, key: str) -> None:
        try:
            await self.redis.delete(self._key(key))
        except RedisError:
            log.warning("rate_limit_redis_unavailable", limiter=self.name)
