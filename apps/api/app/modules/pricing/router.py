from __future__ import annotations

from fastapi import APIRouter, Request

from app.api.deps import DbSession, SettingsDep
from app.core.errors import ErrorResponse, PayloadTooLarge, RateLimited
from app.core.rate_limit import RateLimiter
from app.modules.credentials.resolve import providers_for
from app.modules.developer.keys import CurrentPrincipal, workspace_of
from app.modules.plans.metering import consume
from app.modules.plans.plans import Metric
from app.modules.pricing import service
from app.modules.pricing.schemas import CompareOut, CompareRequest, PricingOut

router = APIRouter(tags=["pricing"])


@router.get("/pricing", response_model=PricingOut)
async def list_pricing() -> PricingOut:
    """Official list prices per model, with source and date. Null where none is published."""
    return service.pricing()


@router.post(
    "/compare",
    response_model=CompareOut,
    responses={
        401: {"model": ErrorResponse},
        413: {"model": ErrorResponse},
        422: {"model": ErrorResponse},
        429: {"model": ErrorResponse},
    },
)
async def compare(
    body: CompareRequest,
    request: Request,
    principal: CurrentPrincipal,
    settings: SettingsDep,
    db: DbSession,
) -> CompareOut:
    """Count a text (and optionally its rewrite) with each model's own tokenizer.

    Counts from different tokenizers are different units; each row also carries the
    input cost at that model's listed price, which is comparable across models.
    """
    longest = max(len(body.original), len(body.optimized or ""))
    if longest > settings.analyze_max_chars:
        raise PayloadTooLarge(
            f"Text is longer than {settings.analyze_max_chars:,} characters.",
            details={"max_chars": settings.analyze_max_chars},
        )
    limiter: RateLimiter = request.app.state.analyze_limiter
    if not await limiter.hit(f"compare:{principal.user.id}"):
        raise RateLimited("Too many comparison requests. Wait a moment and try again.")
    workspace = await workspace_of(db, principal)
    await consume(db, workspace, Metric.COMPARE)
    providers = await providers_for(request, db, workspace)
    return await service.compare(providers.registry, body)
