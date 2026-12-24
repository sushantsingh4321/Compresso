from __future__ import annotations

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field

from app.modules.plans.schemas import PlanOut


class ClientErrorRequest(BaseModel):
    #: "render" (an error page was shown), "error" (window error), "rejection".
    kind: Literal["render", "error", "rejection"]
    message: str = Field(max_length=2000)
    #: Page path only; the query string is dropped by the client.
    page: str = Field(max_length=200)
    digest: str | None = Field(default=None, max_length=64)
    release: str | None = Field(default=None, max_length=64)


class ErrorGroupOut(BaseModel):
    fingerprint: str
    source: Literal["api", "web"]
    kind: str
    message: str
    route: str
    events: int
    users: int
    first_seen: datetime
    last_seen: datetime
    last_request_id: str | None
    last_release: str | None


class ErrorsOut(BaseModel):
    days: int
    events: int
    groups: list[ErrorGroupOut]
    #: An outside error-tracking service (e.g. Sentry). None is built in.
    external_tracking: Literal["not_configured"] = "not_configured"


class RouteStatsOut(BaseModel):
    route: str
    requests: int
    client_errors: int
    server_errors: int
    p50_ms: float | None
    p95_ms: float | None


class CheckOut(BaseModel):
    #: database, redis, anthropic (the server's key) or error_tracking.
    name: str
    status: Literal["ok", "unavailable", "not_configured"]
    detail: str | None = None


class HealthOut(BaseModel):
    version: str
    environment: str
    started_at: datetime
    window_minutes: int
    #: Statistics cover only the API process that answered.
    scope: Literal["this_process"] = "this_process"
    total: RouteStatsOut
    routes: list[RouteStatsOut]
    checks: list[CheckOut]


class MetricOut(BaseModel):
    id: str
    label: str


class PublicPlansOut(BaseModel):
    plans: list[PlanOut]
    #: The metered features, in display order, with their labels.
    metrics: list[MetricOut]
    billing_configured: bool
    signup_mode: Literal["open", "invite"]


class SupportOut(BaseModel):
    email: str | None
