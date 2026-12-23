from __future__ import annotations

from fastapi import APIRouter, Request

from app.api.deps import SettingsDep
from app.core.config import Settings
from app.core.errors import ErrorResponse, PayloadTooLarge, RateLimited
from app.core.rate_limit import RateLimiter
from app.modules.developer.keys import CurrentPrincipal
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


def _rate_limit(request: Request, key: str) -> None:
    limiter: RateLimiter = request.app.state.optimize_limiter
    if not limiter.hit(key):
        raise RateLimited("Too many optimization requests. Wait a moment and try again.")


@router.get("/optimize/capabilities", response_model=CapabilitiesOut)
async def optimize_capabilities(request: Request, settings: SettingsDep) -> CapabilitiesOut:
    """Modes, levels and whether Claude rewriting is configured on this server."""
    return service.capabilities(request.app.state.rewriter, settings)


async def _optimize(
    mode: Mode, body: OptimizeRequest, request: Request, user_id: str, settings: Settings
) -> OptimizeOut:
    _check_size(settings, body.text)
    _rate_limit(request, f"optimize:{user_id}")
    registry, rewriter, llm_limiter = _state(request)
    return await service.optimize(
        registry, rewriter, settings, llm_limiter, f"llm:{user_id}", mode, body
    )


@router.post("/optimize/text", response_model=OptimizeOut, responses=ERRORS)
async def optimize_text(
    body: OptimizeRequest, request: Request, principal: CurrentPrincipal, settings: SettingsDep
) -> OptimizeOut:
    """Suggest meaning-preserving edits for human-readable text.

    Every edit is listed separately against the original, with the tokens it saves on
    the chosen model's tokenizer and the result of checking it.
    """
    return await _optimize(Mode.TEXT, body, request, str(principal.user.id), settings)


@router.post("/optimize/prompt", response_model=OptimizeOut, responses=ERRORS)
async def optimize_prompt(
    body: OptimizeRequest, request: Request, principal: CurrentPrincipal, settings: SettingsDep
) -> OptimizeOut:
    """Suggest edits for a prompt, leaving code, examples, schemas and variables intact."""
    return await _optimize(Mode.PROMPT, body, request, str(principal.user.id), settings)


@router.post("/verify", response_model=VerifyOut, responses=ERRORS)
async def verify(
    body: VerifyRequest, request: Request, principal: CurrentPrincipal, settings: SettingsDep
) -> VerifyOut:
    """Check that a rewrite keeps the original's critical information, and count both."""
    _check_size(settings, body.original, body.optimized)
    _rate_limit(request, f"verify:{principal.user.id}")
    registry, rewriter, llm_limiter = _state(request)
    return await service.verify(
        registry, rewriter, settings, llm_limiter, f"llm:{principal.user.id}", body
    )
