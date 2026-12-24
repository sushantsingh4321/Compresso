"""In-process request statistics for the admin health view.

Each API process keeps per-minute counts and latencies for the last WINDOW_MINUTES.
With several replicas each process reports only its own traffic; CloudWatch (ALB metrics
and alarms, infrastructure/terraform/monitoring.tf) is the fleet-wide view.
"""

from __future__ import annotations

import statistics
import time
from collections import defaultdict
from dataclasses import dataclass, field
from typing import Any

WINDOW_MINUTES = 15
#: Latency samples kept per route per minute, so memory stays bounded under load.
MAX_SAMPLES = 500


@dataclass
class _Bucket:
    count: int = 0
    client_errors: int = 0
    server_errors: int = 0
    durations: list[float] = field(default_factory=list)


@dataclass(frozen=True)
class RouteStats:
    route: str
    requests: int
    client_errors: int
    server_errors: int
    p50_ms: float | None
    p95_ms: float | None


def route_template(scope: Any) -> str:
    """The matched route ("/api/v1/history/{run_id}"), never the raw path, so ids don't
    become separate rows. Routes of nested routers carry only their own part."""
    template = getattr(scope.get("route"), "path", None)
    if not template:
        return "(no route)"
    path = str(scope.get("path", ""))
    prefix = "/api/v1"
    if path.startswith(prefix) and not str(template).startswith(prefix):
        return prefix + str(template)
    return str(template)


def _percentile(values: list[float], p: int) -> float | None:
    if not values:
        return None
    if len(values) == 1:
        return round(values[0], 1)
    return round(statistics.quantiles(values, n=100, method="inclusive")[p - 1], 1)


class RequestStats:
    def __init__(self, clock: object = time.time) -> None:
        self._clock = clock
        self.started_at = time.time()
        self._minutes: dict[int, dict[str, _Bucket]] = {}

    def _now(self) -> float:
        return float(self._clock())  # type: ignore[operator]

    def record(self, method: str, route: str, status: int, duration_ms: float) -> None:
        minute = int(self._now() // 60)
        buckets = self._minutes.setdefault(minute, defaultdict(_Bucket))
        b = buckets[f"{method} {route}"]
        b.count += 1
        if 400 <= status < 500:
            b.client_errors += 1
        elif status >= 500:
            b.server_errors += 1
        if len(b.durations) < MAX_SAMPLES:
            b.durations.append(duration_ms)
        for old in [m for m in self._minutes if m <= minute - WINDOW_MINUTES]:
            del self._minutes[old]

    def snapshot(self) -> tuple[RouteStats, list[RouteStats]]:
        """Totals and per-route statistics over the window, busiest routes first."""
        oldest = int(self._now() // 60) - WINDOW_MINUTES
        merged: dict[str, _Bucket] = defaultdict(_Bucket)
        for minute, buckets in self._minutes.items():
            if minute <= oldest:
                continue
            for route, b in buckets.items():
                m = merged[route]
                m.count += b.count
                m.client_errors += b.client_errors
                m.server_errors += b.server_errors
                m.durations.extend(b.durations)

        def stats(route: str, b: _Bucket) -> RouteStats:
            return RouteStats(
                route=route,
                requests=b.count,
                client_errors=b.client_errors,
                server_errors=b.server_errors,
                p50_ms=_percentile(b.durations, 50),
                p95_ms=_percentile(b.durations, 95),
            )

        total = _Bucket()
        for b in merged.values():
            total.count += b.count
            total.client_errors += b.client_errors
            total.server_errors += b.server_errors
            total.durations.extend(b.durations)
        routes = sorted((stats(r, b) for r, b in merged.items()), key=lambda s: -s.requests)
        return stats("all", total), routes
