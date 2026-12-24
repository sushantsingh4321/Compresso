"""Error tracking (stored in the database) and the health view."""

from __future__ import annotations

import hashlib
import traceback
import uuid
from datetime import UTC, datetime, timedelta
from pathlib import Path

import structlog
from fastapi import FastAPI, Request
from sqlalchemy import func, select, text
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.monitoring import WINDOW_MINUTES, RequestStats, RouteStats, route_template
from app.models import ErrorEvent
from app.models._mixins import utcnow
from app.modules.ops.schemas import (
    CheckOut,
    ClientErrorRequest,
    ErrorGroupOut,
    ErrorsOut,
    HealthOut,
    RouteStatsOut,
)

log = structlog.get_logger(__name__)
APP_ROOT = Path(__file__).resolve().parents[2]


def fingerprint(*parts: str) -> str:
    return hashlib.sha256("\x1f".join(parts).encode()).hexdigest()


def where_raised(exc: BaseException) -> str:
    """The innermost frame inside the app ("modules/history/service.py:42 in get_run"),
    or the innermost frame at all. File, line and function only: no values."""
    frames = traceback.extract_tb(exc.__traceback__)
    ours = [f for f in frames if f.filename.startswith(str(APP_ROOT))]
    candidates = ours or list(frames)
    if not candidates:
        return "unknown location"
    frame = candidates[-1]
    try:
        name = str(Path(frame.filename).resolve().relative_to(APP_ROOT))
    except ValueError:
        name = Path(frame.filename).name
    return f"{name}:{frame.lineno} in {frame.name}"


async def record_api_error(request: Request, exc: BaseException) -> None:
    """Store an unhandled API error. Uses its own session (the request's may be broken)
    and never raises: a failure to record must not hide the original error."""
    app: FastAPI = request.app
    try:
        route = route_template(request.scope)
        kind = type(exc).__name__[:120]
        place = where_raised(exc)
        user_id = await _signed_in_user(request)
        async with app.state.db.sessionmaker() as s:
            s.add(
                ErrorEvent(
                    source="api",
                    fingerprint=fingerprint("api", kind, place, route),
                    kind=kind,
                    message=place[:300],
                    route=route[:200],
                    status=500,
                    request_id=request.scope.get("state", {}).get("request_id"),
                    release=app.state.settings.version[:64],
                    user_id=user_id,
                    created_at=utcnow(),
                )
            )
            await s.commit()
    except Exception:
        log.warning("error_event_not_recorded", exc_info=True)


async def _signed_in_user(request: Request) -> uuid.UUID | None:
    from app.modules.auth.service import resolve_session  # avoid an import cycle

    settings = request.app.state.settings
    token = request.cookies.get(settings.session_cookie_name)
    if not token:
        return None
    async with request.app.state.db.sessionmaker() as s:
        session = await resolve_session(
            s, token=token, secret=settings.session_secret.get_secret_value()
        )
        return session.user_id if session else None


def _first_line(message: str) -> str:
    line = message.strip().splitlines()[0] if message.strip() else ""
    return line[:300]


async def record_client_error(
    db: AsyncSession, body: ClientErrorRequest, user_id: uuid.UUID | None
) -> None:
    message = _first_line(body.message) or "(no message)"
    page = body.page.split("?")[0].split("#")[0][:200] or "/"
    db.add(
        ErrorEvent(
            source="web",
            fingerprint=fingerprint("web", body.kind, message, page),
            kind=body.kind,
            message=message,
            route=page,
            status=None,
            request_id=body.digest,
            release=body.release,
            user_id=user_id,
            created_at=utcnow(),
        )
    )
    await db.commit()


async def error_groups(db: AsyncSession, days: int) -> ErrorsOut:
    since = utcnow() - timedelta(days=days)
    window = ErrorEvent.created_at >= since
    total = int(await db.scalar(select(func.count()).select_from(ErrorEvent).where(window)) or 0)
    rows = (
        await db.execute(
            select(
                ErrorEvent.fingerprint,
                func.count(),
                func.count(func.distinct(ErrorEvent.user_id)),
                func.min(ErrorEvent.created_at),
                func.max(ErrorEvent.created_at),
            )
            .where(window)
            .group_by(ErrorEvent.fingerprint)
            .order_by(func.max(ErrorEvent.created_at).desc())
            .limit(100)
        )
    ).all()
    groups: list[ErrorGroupOut] = []
    for fp, events, users, first, last in rows:
        latest = await db.scalar(
            select(ErrorEvent)
            .where(ErrorEvent.fingerprint == fp, window)
            .order_by(ErrorEvent.created_at.desc())
            .limit(1)
        )
        if latest is None:
            continue
        groups.append(
            ErrorGroupOut(
                fingerprint=fp,
                source=latest.source,
                kind=latest.kind,
                message=latest.message,
                route=latest.route,
                events=int(events),
                users=int(users),
                first_seen=first,
                last_seen=last,
                last_request_id=latest.request_id,
                last_release=latest.release,
            )
        )
    return ErrorsOut(days=days, events=total, groups=groups)


def _route_out(s: RouteStats) -> RouteStatsOut:
    return RouteStatsOut(
        route=s.route,
        requests=s.requests,
        client_errors=s.client_errors,
        server_errors=s.server_errors,
        p50_ms=s.p50_ms,
        p95_ms=s.p95_ms,
    )


async def health(app: FastAPI, db: AsyncSession) -> HealthOut:
    stats: RequestStats = app.state.request_stats
    total, routes = stats.snapshot()
    checks: list[CheckOut] = []
    try:
        await db.execute(text("SELECT 1"))
        checks.append(CheckOut(name="database", status="ok"))
    except Exception as exc:
        checks.append(CheckOut(name="database", status="unavailable", detail=type(exc).__name__))
    if app.state.redis is None:
        checks.append(
            CheckOut(
                name="redis",
                status="not_configured",
                detail="Rate limits are kept per process.",
            )
        )
    else:
        try:
            await app.state.redis.ping()
            checks.append(CheckOut(name="redis", status="ok"))
        except Exception as exc:
            checks.append(CheckOut(name="redis", status="unavailable", detail=type(exc).__name__))
    checks.append(
        CheckOut(
            name="anthropic",
            status="ok" if app.state.rewriter is not None else "not_configured",
            detail=None
            if app.state.rewriter is not None
            else "Claude features need a user's own key.",
        )
    )
    checks.append(
        CheckOut(
            name="error_tracking",
            status="not_configured",
            detail="Errors are stored in the database and listed under Errors.",
        )
    )
    settings = app.state.settings
    return HealthOut(
        version=settings.version,
        environment=settings.environment,
        started_at=datetime.fromtimestamp(stats.started_at, tz=UTC),
        window_minutes=WINDOW_MINUTES,
        total=_route_out(total),
        routes=[_route_out(r) for r in routes[:30]],
        checks=checks,
    )
