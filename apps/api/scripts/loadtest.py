"""Closed-loop load test against a running Compresso API.

    COMPRESSO_API_KEY=cmp_... python -m scripts.loadtest --base-url https://staging.example.com \
        --endpoint optimize --concurrency 20 --duration 60

Each virtual user sends one request, waits for the answer, and repeats. Reports
throughput, status codes and latency percentiles. Use an account on the Unlimited plan
and raise the per-key and per-endpoint rate limits on the target, or most requests will
be answered 429 (which this tool reports, so the limits themselves can be tested too).
"""

from __future__ import annotations

import argparse
import asyncio
import json
import os
import statistics
import time
from collections import Counter

import httpx

TEXT = (
    "In order to complete the quarterly report, we are currently in the process of reviewing "
    "a large number of customer support tickets. Due to the fact that the deadline is "
    "5 March 2026, it is absolutely essential that we do not miss any tickets that mention "
    "refunds over $500. Please make sure to always include the ticket ID."
)

BODIES: dict[str, tuple[str, dict[str, object]]] = {
    "analyze": (
        "/api/v1/analyze",
        {"text": TEXT, "models": ["gpt-4o"], "include_tokens": False, "include_insights": True},
    ),
    "optimize": (
        "/api/v1/optimize/text",
        {"text": TEXT, "model": "gpt-4o", "level": "balanced", "use_llm": False},
    ),
    "compare": (
        "/api/v1/compare",
        {"original": TEXT, "models": ["gpt-4o", "gpt-4.1", "gemini-3-flash-preview"]},
    ),
}


def percentile(values: list[float], p: float) -> float:
    if not values:
        return float("nan")
    ordered = sorted(values)
    k = (len(ordered) - 1) * p
    lo, hi = int(k), min(int(k) + 1, len(ordered) - 1)
    return ordered[lo] + (ordered[hi] - ordered[lo]) * (k - lo)


async def run(
    base_url: str, key: str, endpoint: str, concurrency: int, duration: float
) -> dict[str, object]:
    path, body = BODIES[endpoint]
    latencies: list[float] = []
    statuses: Counter[str] = Counter()
    deadline = time.perf_counter() + duration
    headers = {"Authorization": f"Bearer {key}"}

    async with httpx.AsyncClient(base_url=base_url, timeout=30.0, headers=headers) as client:

        async def user() -> None:
            while time.perf_counter() < deadline:
                start = time.perf_counter()
                try:
                    r = await client.post(path, json=body)
                    statuses[str(r.status_code)] += 1
                    if r.status_code == 200:
                        latencies.append((time.perf_counter() - start) * 1000)
                except httpx.HTTPError as exc:
                    statuses[type(exc).__name__] += 1

        started = time.perf_counter()
        await asyncio.gather(*(user() for _ in range(concurrency)))
        elapsed = time.perf_counter() - started

    total = sum(statuses.values())
    return {
        "endpoint": path,
        "concurrency": concurrency,
        "duration_s": round(elapsed, 1),
        "requests": total,
        "ok": len(latencies),
        "requests_per_s": round(total / elapsed, 1),
        "statuses": dict(statuses),
        "latency_ms_ok": {
            "p50": round(percentile(latencies, 0.50), 1),
            "p95": round(percentile(latencies, 0.95), 1),
            "p99": round(percentile(latencies, 0.99), 1),
            "mean": round(statistics.fmean(latencies), 1) if latencies else None,
        },
    }


def main() -> int:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument("--base-url", required=True)
    parser.add_argument("--endpoint", choices=sorted(BODIES), default="optimize")
    parser.add_argument("--concurrency", type=int, default=10)
    parser.add_argument("--duration", type=float, default=30)
    args = parser.parse_args()
    key = os.environ.get("COMPRESSO_API_KEY")
    if not key:
        parser.error("set COMPRESSO_API_KEY to an API key for the target")
    result = asyncio.run(run(args.base_url, key, args.endpoint, args.concurrency, args.duration))
    print(json.dumps(result, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
