"""Public site information (plans, support), browser error reports and admin operations."""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Query, Request, Response

from app.api.deps import DbSession, SettingsDep
from app.core.errors import ErrorResponse, RateLimited
from app.core.rate_limit import RateLimiter
from app.modules.admin.router import Admin
from app.modules.ops import service
from app.modules.ops.schemas import (
    ClientErrorRequest,
    ErrorsOut,
    HealthOut,
    MetricOut,
    PublicPlansOut,
    SupportOut,
)
from app.modules.plans.plans import METRIC_LABELS, PLANS, Metric
from app.modules.plans.router import plan_out

router = APIRouter(tags=["operations"])

ERRORS: dict[int | str, dict[str, object]] = {
    401: {"model": ErrorResponse},
    403: {"model": ErrorResponse},
    422: {"model": ErrorResponse},
    429: {"model": ErrorResponse},
}


@router.get("/plans", response_model=PublicPlansOut)
async def public_plans(settings: SettingsDep) -> PublicPlansOut:
    """Plans offered on this server and their monthly limits. No prices: billing is not
    set up, so plans are assigned by an administrator."""
    return PublicPlansOut(
        plans=[plan_out(p) for p in PLANS.values() if p.listed],
        metrics=[MetricOut(id=m.value, label=METRIC_LABELS[m]) for m in Metric],
        billing_configured=False,
        signup_mode=settings.signup_mode,
    )


@router.get("/support", response_model=SupportOut)
async def support(settings: SettingsDep) -> SupportOut:
    """How to reach the people who run this server (COMPRESSO_SUPPORT_EMAIL)."""
    return SupportOut(email=settings.support_email)


def _client_ip(request: Request) -> str:
    return request.client.host if request.client else "unknown"


@router.post("/client-errors", status_code=204, responses=ERRORS)
async def client_error(body: ClientErrorRequest, request: Request, db: DbSession) -> Response:
    """Report an error the web app hit in the browser. Rate limited per address."""
    limiter: RateLimiter = request.app.state.client_error_limiter
    if not await limiter.hit(f"client-error:{_client_ip(request)}"):
        raise RateLimited("Too many error reports.")
    user_id = await service._signed_in_user(request)
    await service.record_client_error(db, body, user_id)
    return Response(status_code=204)


@router.get("/admin/errors", response_model=ErrorsOut, responses=ERRORS)
async def errors(
    _: Admin, db: DbSession, days: Annotated[int, Query(ge=1, le=90)] = 7
) -> ErrorsOut:
    """Errors grouped by problem, most recent first (up to 100 groups)."""
    return await service.error_groups(db, days)


@router.get("/admin/health", response_model=HealthOut, responses=ERRORS)
async def health(_: Admin, request: Request, db: DbSession) -> HealthOut:
    """Dependencies and request statistics of the API process that answers."""
    return await service.health(request.app, db)
