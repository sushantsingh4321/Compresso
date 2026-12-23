"""Plans and their monthly limits.

Limits are this server's configuration, not prices: billing is not implemented, so a
workspace's plan is changed by an administrator. `None` means no monthly limit.
"""

from __future__ import annotations

import enum
from dataclasses import dataclass, field


class Metric(enum.StrEnum):
    ANALYZE = "analyze"
    OPTIMIZE = "optimize"
    VERIFY = "verify"
    COMPARE = "compare"
    CLAUDE = "claude"
    DOCUMENT = "document"
    API_REQUEST = "api_request"


METRIC_LABELS: dict[Metric, str] = {
    Metric.ANALYZE: "Token analyses",
    Metric.OPTIMIZE: "Optimizations",
    Metric.VERIFY: "Verifications",
    Metric.COMPARE: "Model comparisons",
    Metric.CLAUDE: "Claude rewrites and reviews",
    Metric.DOCUMENT: "Document uploads",
    Metric.API_REQUEST: "API-key requests",
}


@dataclass(frozen=True)
class Plan:
    id: str
    name: str
    description: str
    limits: dict[Metric, int | None] = field(default_factory=dict)
    #: Whether people can see it on the plan page (internal plans are assignable only).
    listed: bool = True


PLANS: dict[str, Plan] = {
    "free": Plan(
        id="free",
        name="Free",
        description="For trying Compresso and occasional use.",
        limits={
            Metric.ANALYZE: 3000,
            Metric.OPTIMIZE: 500,
            Metric.VERIFY: 500,
            Metric.COMPARE: 500,
            Metric.CLAUDE: 25,
            Metric.DOCUMENT: 50,
            Metric.API_REQUEST: 1000,
        },
    ),
    "pro": Plan(
        id="pro",
        name="Pro",
        description="For daily use and small integrations.",
        limits={
            Metric.ANALYZE: 50_000,
            Metric.OPTIMIZE: 10_000,
            Metric.VERIFY: 10_000,
            Metric.COMPARE: 10_000,
            Metric.CLAUDE: 1000,
            Metric.DOCUMENT: 2000,
            Metric.API_REQUEST: 50_000,
        },
    ),
    "unlimited": Plan(
        id="unlimited",
        name="Unlimited",
        description="No monthly limits. Assigned by an administrator.",
        limits=dict.fromkeys(Metric),
        listed=False,
    ),
}

DEFAULT_PLAN = "free"


def plan_for(plan_id: str) -> Plan:
    return PLANS.get(plan_id, PLANS[DEFAULT_PLAN])
