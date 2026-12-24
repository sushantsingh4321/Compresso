"""Getting-started checklist. Every step is worked out from what the account has done."""

from __future__ import annotations

from typing import Any

from sqlalchemy import exists, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import (
    ApiKey,
    OptimizationEvent,
    OptimizationRun,
    Project,
    ProviderCredential,
    UsageCounter,
    User,
    Workspace,
)
from app.models._mixins import utcnow
from app.modules.beta.schemas import OnboardingOut, OnboardingStepOut
from app.modules.plans.plans import Metric


async def _any(db: AsyncSession, *where: Any) -> bool:
    return bool(await db.scalar(select(exists().where(*where))))


def _used(workspace: Workspace, metric: Metric) -> tuple[Any, ...]:
    return (
        UsageCounter.workspace_id == workspace.id,
        UsageCounter.metric == metric.value,
        UsageCounter.count > 0,
    )


async def status(db: AsyncSession, user: User, workspace: Workspace) -> OnboardingOut:
    w = workspace.id
    optimized = await _any(db, OptimizationEvent.workspace_id == w) or await _any(
        db, *_used(workspace, Metric.OPTIMIZE)
    )
    steps = [
        OnboardingStepOut(id="analyze", done=await _any(db, *_used(workspace, Metric.ANALYZE))),
        OnboardingStepOut(id="optimize", done=optimized),
        OnboardingStepOut(id="save", done=await _any(db, OptimizationRun.workspace_id == w)),
        OnboardingStepOut(id="compare", done=await _any(db, *_used(workspace, Metric.COMPARE))),
        OnboardingStepOut(id="project", done=await _any(db, Project.workspace_id == w)),
        OnboardingStepOut(
            id="api_key", done=await _any(db, ApiKey.workspace_id == w), optional=True
        ),
        OnboardingStepOut(
            id="provider_key",
            done=await _any(db, ProviderCredential.workspace_id == w),
            optional=True,
        ),
    ]
    return OnboardingOut(dismissed=user.onboarding_dismissed_at is not None, steps=steps)


async def set_dismissed(
    db: AsyncSession, user: User, workspace: Workspace, dismissed: bool
) -> OnboardingOut:
    user.onboarding_dismissed_at = utcnow() if dismissed else None
    await db.commit()
    return await status(db, user, workspace)
