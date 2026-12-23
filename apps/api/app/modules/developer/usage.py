"""Records one row per API-key request, after the response, and summarises usage."""

from __future__ import annotations

import time
from collections import defaultdict
from datetime import timedelta
from typing import Any

import structlog
from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession
from starlette.types import ASGIApp, Message, Receive, Scope, Send

from app.core.config import API_V1_PREFIX
from app.models import ApiKey, ApiUsage, Workspace
from app.models._mixins import as_utc, utcnow
from app.modules.developer.schemas import DayUsage, EndpointUsage, KeyUsage, UsageOut

log = structlog.get_logger()


class UsageMiddleware:
    """Writes an ApiUsage row for requests authenticated with an API key.

    The Principal dependency marks the request (scope state ``api_usage``); requests
    without a key, and requests rejected before the key was read, are not recorded.
    Only the method, route, status, duration and body size are kept, never content.
    """

    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return
        started = time.perf_counter()
        status = 500

        async def capture(message: Message) -> None:
            nonlocal status
            if message["type"] == "http.response.start":
                status = int(message["status"])
            await send(message)

        try:
            await self.app(scope, receive, capture)
        finally:
            mark: dict[str, Any] | None = scope.get("state", {}).get("api_usage")
            if mark is not None:
                await self._record(scope, mark, status, started)

    async def _record(
        self, scope: Scope, mark: dict[str, Any], status: int, started: float
    ) -> None:
        template = getattr(scope.get("route"), "path", None)
        path = str(scope.get("path", ""))
        if template and not str(template).startswith(API_V1_PREFIX):
            template = API_V1_PREFIX + str(template)
        endpoint = template or path
        headers = dict(scope.get("headers") or [])
        try:
            size = int(headers.get(b"content-length", b"0"))
        except ValueError:
            size = 0
        try:
            db = scope["app"].state.db
            async with db.sessionmaker() as session:
                session.add(
                    ApiUsage(
                        workspace_id=mark["workspace_id"],
                        api_key_id=mark["key_id"],
                        method=scope.get("method", "")[:8],
                        endpoint=str(endpoint)[:120],
                        status_code=status,
                        duration_ms=int((time.perf_counter() - started) * 1000),
                        request_bytes=max(0, size),
                    )
                )
                await session.commit()
        except Exception:  # usage logging must never break a response
            log.exception("api_usage_record_failed")


async def purge_old(db: AsyncSession, workspace: Workspace, retention_days: int) -> None:
    cutoff = utcnow() - timedelta(days=retention_days)
    await db.execute(
        delete(ApiUsage).where(ApiUsage.workspace_id == workspace.id, ApiUsage.created_at < cutoff)
    )
    await db.commit()


async def summary(db: AsyncSession, workspace: Workspace, days: int) -> UsageOut:
    now = utcnow()
    since = (now - timedelta(days=days - 1)).replace(hour=0, minute=0, second=0, microsecond=0)
    rows = list(
        await db.scalars(
            select(ApiUsage).where(
                ApiUsage.workspace_id == workspace.id, ApiUsage.created_at >= since
            )
        )
    )
    keys = {
        k.id: k for k in await db.scalars(select(ApiKey).where(ApiKey.workspace_id == workspace.id))
    }

    per_day: dict[Any, list[int]] = {}
    for i in range(days):
        per_day[(since + timedelta(days=i)).date()] = [0, 0]
    per_endpoint: dict[tuple[str, str], list[int]] = defaultdict(lambda: [0, 0, 0])
    per_key: dict[Any, list[int]] = defaultdict(lambda: [0, 0])
    errors = limited = 0
    for r in rows:
        failed = r.status_code >= 400
        errors += failed
        limited += r.status_code == 429
        day = per_day.setdefault(as_utc(r.created_at).date(), [0, 0])
        day[0] += 1
        day[1] += failed
        e = per_endpoint[(r.method, r.endpoint)]
        e[0] += 1
        e[1] += failed
        e[2] += r.duration_ms
        k = per_key[r.api_key_id]
        k[0] += 1
        k[1] += failed

    return UsageOut(
        days=days,
        since=since,
        requests=len(rows),
        errors=errors,
        rate_limited=limited,
        by_day=[DayUsage(day=d, requests=v[0], errors=v[1]) for d, v in sorted(per_day.items())],
        by_endpoint=sorted(
            (
                EndpointUsage(
                    method=m, endpoint=ep, requests=v[0], errors=v[1], average_ms=v[2] / v[0]
                )
                for (m, ep), v in per_endpoint.items()
            ),
            key=lambda x: (-x.requests, x.endpoint),
        ),
        by_key=sorted(
            (
                KeyUsage(
                    key_id=kid,
                    name=keys[kid].name if kid in keys else None,
                    prefix=keys[kid].prefix if kid in keys else None,
                    requests=v[0],
                    errors=v[1],
                )
                for kid, v in per_key.items()
            ),
            key=lambda x: -x.requests,
        ),
    )
