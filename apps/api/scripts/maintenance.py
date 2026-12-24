"""Scheduled cleanup: python -m scripts.maintenance.

Deletes, across all workspaces:
- browser sessions that expired or were revoked more than a day ago;
- saved results older than their workspace's retention period;
- API usage rows older than COMPRESSO_API_USAGE_RETENTION_DAYS;
- optimization measurements older than COMPRESSO_OPTIMIZATION_METRICS_RETENTION_DAYS;
- error events older than COMPRESSO_ERROR_EVENTS_RETENTION_DAYS.

Safe to run repeatedly. In production it runs as a scheduled ECS task (Phase 7); the
same deletions still happen on read, so a missed run never shows expired data.
"""

from __future__ import annotations

import asyncio
import json
from datetime import timedelta

from sqlalchemy import delete, or_, select

from app.core.config import Settings
from app.core.db import Database
from app.models import (
    ApiUsage,
    ErrorEvent,
    OptimizationEvent,
    OptimizationRun,
    UserSession,
    Workspace,
)
from app.models._mixins import utcnow

GRACE = timedelta(days=1)


async def run(settings: Settings) -> dict[str, int]:
    db = Database(settings.database_dsn)
    now = utcnow()
    counts = {"sessions": 0, "saved_results": 0, "api_usage": 0, "measurements": 0, "errors": 0}
    try:
        async with db.sessionmaker() as s:
            r = await s.execute(
                delete(UserSession).where(
                    or_(UserSession.expires_at < now - GRACE, UserSession.revoked_at < now - GRACE)
                )
            )
            counts["sessions"] = int(getattr(r, "rowcount", 0) or 0)

            rows = await s.execute(
                select(Workspace.id, Workspace.history_retention_days).where(
                    Workspace.history_retention_days.is_not(None)
                )
            )
            for workspace_id, days in rows.all():
                r = await s.execute(
                    delete(OptimizationRun).where(
                        OptimizationRun.workspace_id == workspace_id,
                        OptimizationRun.created_at < now - timedelta(days=int(days or 0)),
                    )
                )
                counts["saved_results"] += int(getattr(r, "rowcount", 0) or 0)

            r = await s.execute(
                delete(ApiUsage).where(
                    ApiUsage.created_at < now - timedelta(days=settings.api_usage_retention_days)
                )
            )
            counts["api_usage"] = int(getattr(r, "rowcount", 0) or 0)

            r = await s.execute(
                delete(OptimizationEvent).where(
                    OptimizationEvent.created_at
                    < now - timedelta(days=settings.optimization_metrics_retention_days)
                )
            )
            counts["measurements"] = int(getattr(r, "rowcount", 0) or 0)

            r = await s.execute(
                delete(ErrorEvent).where(
                    ErrorEvent.created_at
                    < now - timedelta(days=settings.error_events_retention_days)
                )
            )
            counts["errors"] = int(getattr(r, "rowcount", 0) or 0)
            await s.commit()
    finally:
        await db.dispose()
    return counts


def main() -> int:
    counts = asyncio.run(run(Settings()))
    print(json.dumps({"event": "maintenance_done", **counts}))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
