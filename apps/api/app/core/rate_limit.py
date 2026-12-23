"""Fixed-window rate limiter.

The in-memory backend is correct for a single API process only. It is used for the
authentication, analysis, optimization and API-key limits. A shared backend (Redis)
replaces it before running more than one API replica (Phase 7, deployment).
"""

from __future__ import annotations

import time
from dataclasses import dataclass, field
from typing import Protocol


class RateLimiter(Protocol):
    def hit(self, key: str) -> bool:
        """Record one attempt. Returns False when the limit is exceeded."""
        ...

    def reset(self, key: str) -> None: ...


@dataclass
class InMemoryRateLimiter:
    limit: int
    window_seconds: int
    _windows: dict[str, tuple[float, int]] = field(default_factory=dict)

    def hit(self, key: str) -> bool:
        now = time.monotonic()
        start, count = self._windows.get(key, (now, 0))
        if now - start >= self.window_seconds:
            start, count = now, 0
        count += 1
        self._windows[key] = (start, count)
        if len(self._windows) > 50_000:
            self._evict(now)
        return count <= self.limit

    def reset(self, key: str) -> None:
        self._windows.pop(key, None)

    def _evict(self, now: float) -> None:
        expired = [k for k, (s, _) in self._windows.items() if now - s >= self.window_seconds]
        for k in expired:
            del self._windows[k]
