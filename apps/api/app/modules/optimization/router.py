from __future__ import annotations

from fastapi import APIRouter, Request
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import DbSession, SettingsDep
from app.core.config import Settings
from app.core.errors import ErrorResponse, PayloadTooLarge, RateLimited
from app.core.rate_limit import RateLimiter
from app.modules.developer.keys import CurrentPrincipal, Principal, workspace_of
from app.modules.optimization import service
from app.modules.optimization.llm import Rewriter
from app.modules.optimization.protect import Mode
from app.modules.optimization.schemas import (
    CapabilitiesOut,
    OptimizeOut,
    OptimizeRequest,
    VerifyOut,
    VerifyRequest,
)
from app.modules.plans.metering import consume
from app.modules.plans.plans import Metric
from app.modules.tokenization.registry import TokenizerRegistry

router = APIRouter(tags=["optimization"])

ERRORS: dict[int | str, dict[str, object]] = {
    401: {"model": ErrorResponse},
    413: {"model": ErrorResponse},
    422: {"model": ErrorResponse},
    429: {"model": ErrorResponse},
}


def _state(request: Request) -> tuple[TokenizerRegistry, Rewriter | None, RateLimiter]:
    s = request.app.state
    return s.tokenizers, s.rewriter, s.llm_limiter


def _check_size(settings: Settings, *texts: str) -> None:
    longest = max(len(t) for t in texts)
    if longest > settings.analyze_max_chars:
        raise PayloadTooLarge(
            f"Text is longer than {settings.analyze_max_chars:,} characters.",
            details={"max_chars": settings.analyze_max_chars},
        )


async def _rate_limit(request: Request, key: str) -> None:
    limiter: RateLimiter = request.app.state.optimize_limiter
    if not await limiter.hit(key):
        raise RateLimited("Too many optimization requests. Wait a moment and try again.")


@router.get("/optimize/capabilities", response_model=CapabilitiesOut)
async def optimize_capabilities(request: Request, settings: SettingsDep) -> CapabilitiesOut:
    """Modes, levels and whether Claude rewriting is configured on this server."""
    return service.capabilities(request.app.state.rewriter, settings)


async def _meter(
    db: AsyncSession, principal: Principal, request: Request, metric: Metric, use_llm: bool
) -> None:
    workspace = await workspace_of(db, principal)
    await consume(db, workspace, metric)
    if use_llm and request.app.state.rewriter is not None:
        await consume(db, workspace, Metric.CLAUDE)


async def _optimize(
    mode: Mode,
    body: OptimizeRequest,
    request: Request,
    principal: Principal,
    settings: Settings,
    db: AsyncSession,
) -> OptimizeOut:
    user_id = str(principal.user.id)
    _check_size(settings, body.text)
    await _rate_limit(request, f"optimize:{user_id}")
    await _meter(db, principal, request, Metric.OPTIMIZE, body.use_llm)
    registry, rewriter, llm_limiter = _state(request)
    return await service.optimize(
        registry, rewriter, settings, llm_limiter, f"llm:{user_id}", mode, body
    )


@router.post("/optimize/text", response_model=OptimizeOut, responses=ERRORS)
async def optimize_text(
    body: OptimizeRequest,
    request: Request,
    principal: CurrentPrincipal,
    settings: SettingsDep,
    db: DbSession,
) -> OptimizeOut:
    """Suggest meaning-preserving edits for human-readable text.

    Every edit is listed separately against the original, with the tokens it saves on
    the chosen model's tokenizer and the result of checking it.
    """
    return await _optimize(Mode.TEXT, body, request, principal, settings, db)


@router.post("/optimize/prompt", response_model=OptimizeOut, responses=ERRORS)
async def optimize_prompt(
    body: OptimizeRequest,
    request: Request,
    principal: CurrentPrincipal,
    settings: SettingsDep,
    db: DbSession,
) -> OptimizeOut:
    """Suggest edits for a prompt, leaving code, examples, schemas and variables intact."""
    return await _optimize(Mode.PROMPT, body, request, principal, settings, db)


@router.post("/verify", response_model=VerifyOut, responses=ERRORS)
async def verify(
    body: VerifyRequest,
    request: Request,
    principal: CurrentPrincipal,
    settings: SettingsDep,
    db: DbSession,
) -> VerifyOut:
    """Check that a rewrite keeps the original's critical information, and count both."""
    _check_size(settings, body.original, body.optimized)
    await _rate_limit(request, f"verify:{principal.user.id}")
    await _meter(db, principal, request, Metric.VERIFY, body.use_llm)
    registry, rewriter, llm_limiter = _state(request)
    return await service.verify(
        registry, rewriter, settings, llm_limiter, f"llm:{principal.user.id}", body
    )
