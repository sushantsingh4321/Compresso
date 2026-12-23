from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel


class MeterOut(BaseModel):
    metric: str
    label: str
    used: int
    #: Null when the plan has no limit for this metric.
    limit: int | None


class PlanOut(BaseModel):
    id: str
    name: str
    description: str
    limits: dict[str, int | None]


class PlanUsageOut(BaseModel):
    plan: PlanOut
    #: UTC month, YYYY-MM.
    period: str
    resets_at: datetime
    meters: list[MeterOut]
    plans: list[PlanOut]
    #: False: there is no payment integration; an administrator changes plans.
    billing_configured: bool
