from __future__ import annotations

from fastapi import APIRouter, Request

from app.api.deps import DbSession, SettingsDep
from app.core.errors import ErrorResponse, PayloadTooLarge, RateLimited
from app.core.rate_limit import RateLimiter
from app.modules.credentials.resolve import optional_workspace, providers_for
from app.modules.developer.keys import CurrentPrincipal, workspace_of
from app.modules.plans.metering import consume
from app.modules.plans.plans import Metric
from app.modules.tokenization import service
from app.modules.tokenization.registry import MODELS, TOKENIZERS, TokenizerRegistry
from app.modules.tokenization.schemas import (
    AnalyzeOut,
    AnalyzeRequest,
    ModelOut,
    ModelsOut,
    TokenizerOut,
)

router = APIRouter(tags=["tokenization"])


def _registry(request: Request) -> TokenizerRegistry:
    registry: TokenizerRegistry = request.app.state.tokenizers
    return registry


@router.get("/models", response_model=ModelsOut)
async def list_models(request: Request, db: DbSession, settings: SettingsDep) -> ModelsOut:
    """Supported models, their tokenizers and whether each can run on this server.

    Signed in, availability also reflects your own provider keys (Settings).
    """
    registry = _registry(request)
    workspace = await optional_workspace(request, db, settings)
    if workspace is not None:
        registry = (await providers_for(request, db, workspace)).registry
    models: list[ModelOut] = []
    for m in MODELS.values():
        availability, detail = registry.availability(m)
        models.append(
            ModelOut(
                id=m.id,
                display_name=m.display_name,
                provider=m.provider,
                tokenizer_id=m.tokenizer_id,
                count_kind=TOKENIZERS[m.tokenizer_id].count_kind,
                availability=availability,
                availability_detail=detail,
            )
        )
    tokenizers = [
        TokenizerOut(
            id=t.id,
            display_name=t.display_name,
            implementation=t.implementation,
            count_kind=t.count_kind,
            provides_ids=t.provides_ids,
            provides_boundaries=t.provides_boundaries,
            source=t.source,
        )
        for t in TOKENIZERS.values()
    ]
    return ModelsOut(models=models, tokenizers=tokenizers)


@router.post(
    "/analyze",
    response_model=AnalyzeOut,
    responses={
        401: {"model": ErrorResponse},
        413: {"model": ErrorResponse},
        422: {"model": ErrorResponse},
        429: {"model": ErrorResponse},
    },
)
async def analyze(
    body: AnalyzeRequest,
    request: Request,
    principal: CurrentPrincipal,
    settings: SettingsDep,
    db: DbSession,
) -> AnalyzeOut:
    """Tokenize text with one or more models and attribute tokens to words.

    Each model reports its own status: one unavailable tokenizer does not fail the request.
    """
    if len(body.text) > settings.analyze_max_chars:
        raise PayloadTooLarge(
            f"Text is longer than {settings.analyze_max_chars:,} characters.",
            details={"max_chars": settings.analyze_max_chars},
        )
    limiter: RateLimiter = request.app.state.analyze_limiter
    if not await limiter.hit(f"analyze:{principal.user.id}"):
        raise RateLimited("Too many analysis requests. Wait a moment and try again.")
    workspace = await workspace_of(db, principal)
    await consume(db, workspace, Metric.ANALYZE)
    providers = await providers_for(request, db, workspace)
    return await service.analyze(providers.registry, body)
