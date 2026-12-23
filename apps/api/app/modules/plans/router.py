from __future__ import annotations

from fastapi import APIRouter

from app.api.deps import DbSession
from app.core.errors import ErrorResponse
from app.modules.auth.deps import CurrentUser
from app.modules.auth.service import personal_workspace
from app.modules.plans import metering
from app.modules.plans.plans import METRIC_LABELS, PLANS, Metric, Plan, plan_for
from app.modules.plans.schemas import MeterOut, PlanOut, PlanUsageOut

router = APIRouter(tags=["plans"])


def plan_out(plan: Plan) -> PlanOut:
    return PlanOut(
        id=plan.id,
        name=plan.name,
        description=plan.description,
        limits={m.value: plan.limits.get(m) for m in Metric},
    )


@router.get("/plan", response_model=PlanUsageOut, responses={401: {"model": ErrorResponse}})
async def get_plan(user: CurrentUser, db: DbSession) -> PlanUsageOut:
    """The workspace's plan and this month's metered usage against its limits."""
    workspace = await personal_workspace(db, user)
    plan = plan_for(workspace.plan)
    counts = await metering.used(db, workspace)
    return PlanUsageOut(
        plan=plan_out(plan),
        period=metering.period_of(),
        resets_at=metering.next_reset(),
        meters=[
            MeterOut(
                metric=m.value,
                label=METRIC_LABELS[m],
                used=counts.get(m.value, 0),
                limit=plan.limits.get(m),
            )
            for m in Metric
        ],
        plans=[plan_out(p) for p in PLANS.values() if p.listed or p.id == plan.id],
        billing_configured=False,
    )
