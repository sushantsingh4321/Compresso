"""Monthly metering with an atomic, limit-aware increment."""

from __future__ import annotations

import uuid
from datetime import UTC, datetime

from sqlalchemy import ColumnElement, select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.errors import AppError
from app.models import UsageCounter, Workspace
from app.models._mixins import utcnow
from app.modules.plans.plans import METRIC_LABELS, Metric, plan_for


class QuotaExceeded(AppError):
    status_code = 429
    code = "quota_exceeded"


def period_of(now: datetime | None = None) -> str:
    return (now or utcnow()).strftime("%Y-%m")


def next_reset(now: datetime | None = None) -> datetime:
    now = now or utcnow()
    year, month = (now.year + 1, 1) if now.month == 12 else (now.year, now.month + 1)
    return datetime(year, month, 1, tzinfo=UTC)


def _where(workspace_id: uuid.UUID, period: str, metric: Metric) -> tuple[ColumnElement[bool], ...]:
    return (
        UsageCounter.workspace_id == workspace_id,
        UsageCounter.period == period,
        UsageCounter.metric == metric.value,
    )


async def consume(db: AsyncSession, workspace: Workspace, metric: Metric, amount: int = 1) -> None:
    """Count one use, or raise QuotaExceeded if the plan's monthly limit is reached.

    The increment is a single conditional UPDATE, so concurrent requests cannot push
    the count past the limit.
    """
    # Read before any rollback: a rollback expires loaded objects.
    workspace_id = workspace.id
    plan = plan_for(workspace.plan)
    limit = plan.limits.get(metric)
    period = period_of()
    for _ in range(2):
        stmt = update(UsageCounter).where(*_where(workspace_id, period, metric))
        if limit is not None:
            stmt = stmt.where(UsageCounter.count + amount <= limit)
        result = await db.execute(stmt.values(count=UsageCounter.count + amount))
        if getattr(result, "rowcount", 0):
            await db.commit()
            return
        exists = await db.scalar(
            select(UsageCounter.id).where(*_where(workspace_id, period, metric))
        )
        if exists is not None:
            await db.rollback()
            label = METRIC_LABELS[metric].lower()
            reset = next_reset()
            raise QuotaExceeded(
                f"This workspace has used its {limit or 0:,} {label} for this month on the"
                f" {plan.name} plan. The limit resets on"
                f" {reset.day} {reset:%B %Y} (UTC).",
                details={
                    "metric": metric.value,
                    "limit": limit,
                    "resets_at": next_reset().isoformat(),
                },
            )
        if limit is not None and amount > limit:
            raise QuotaExceeded(
                f"This request needs more than the plan's monthly {METRIC_LABELS[metric].lower()}.",
                details={"metric": metric.value, "limit": limit},
            )
        db.add(
            UsageCounter(
                workspace_id=workspace_id, period=period, metric=metric.value, count=amount
            )
        )
        try:
            await db.commit()
            return
        except IntegrityError:  # another request created the row first; retry the update
            await db.rollback()
    raise QuotaExceeded("Could not record usage. Try again.")


async def used(db: AsyncSession, workspace: Workspace, period: str | None = None) -> dict[str, int]:
    rows = await db.scalars(
        select(UsageCounter).where(
            UsageCounter.workspace_id == workspace.id,
            UsageCounter.period == (period or period_of()),
        )
    )
    return {r.metric: r.count for r in rows}
