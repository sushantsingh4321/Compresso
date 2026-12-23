from __future__ import annotations

import asyncio

import structlog

from app.core.errors import AppError
from app.modules.tokenization import analysis
from app.modules.tokenization.base import Token, TokenizerFailed, TokenizerUnavailable
from app.modules.tokenization.registry import MODELS, TOKENIZERS, TokenizerRegistry
from app.modules.tokenization.schemas import (
    AnalyzeOut,
    AnalyzeRequest,
    ExpensiveWordOut,
    InsightsOut,
    ModelResult,
    RepeatedPhraseOut,
    ResultError,
    TextStatsOut,
    TokenOut,
    WordOut,
)

log = structlog.get_logger(__name__)


def utf16_offsets(text: str) -> list[int]:
    """Map each code-point index (0..len) to its UTF-16 code-unit index.

    The API reports offsets in UTF-16 code units so browsers can slice the original
    string directly (JavaScript strings are UTF-16; astral characters take two units).
    """
    out = [0] * (len(text) + 1)
    pos = 0
    for i, ch in enumerate(text):
        out[i] = pos
        pos += 2 if ord(ch) > 0xFFFF else 1
    out[len(text)] = pos
    return out


class UnknownModel(AppError):
    status_code = 422
    code = "unknown_model"


async def _analyze_one(
    registry: TokenizerRegistry,
    model_id: str,
    text: str,
    words: list[analysis.Word],
    include_tokens: bool,
    u16: list[int],
) -> tuple[ModelResult, list[analysis.WordTokens] | None, list[Token] | None]:
    model = MODELS[model_id]
    spec = TOKENIZERS[model.tokenizer_id]
    base = {"model_id": model.id, "tokenizer_id": spec.id, "count_kind": spec.count_kind}
    try:
        result = await registry.adapter(model).tokenize(text)
    except TokenizerUnavailable as exc:
        return (
            ModelResult(
                **base, status="unavailable", error=ResultError(code=exc.code, message=exc.message)
            ),
            None,
            None,
        )
    except TokenizerFailed as exc:
        return (
            ModelResult(
                **base, status="error", error=ResultError(code=exc.code, message=exc.message)
            ),
            None,
            None,
        )
    except Exception:
        log.exception("tokenizer_crashed", model=model.id)
        return (
            ModelResult(
                **base,
                status="error",
                error=ResultError(
                    code="tokenizer_error", message="The tokenizer failed on this text."
                ),
            ),
            None,
            None,
        )

    attributed = analysis.attribute_words(words, result.tokens) if result.tokens else None
    out = ModelResult(
        **{**base, "count_kind": result.kind},
        status="ok",
        token_count=result.count,
        boundaries_available=result.tokens is not None,
        notes=result.notes,
    )
    if include_tokens and result.tokens is not None and attributed is not None:
        out.tokens = [
            TokenOut(
                i=t.index,
                id=t.id,
                start=u16[t.start],
                end=u16[t.end],
                partial=t.partial,
                bytes_hex=t.bytes_hex,
            )
            for t in result.tokens
        ]
        out.words = [
            WordOut(
                start=u16[a.word.start],
                end=u16[a.word.end],
                token_start=a.token_start,
                token_end=a.token_end,
                shared=a.shared,
            )
            for a in attributed
        ]
    return out, attributed, result.tokens


async def analyze(registry: TokenizerRegistry, body: AnalyzeRequest) -> AnalyzeOut:
    unknown = [m for m in body.models if m not in MODELS]
    if unknown:
        raise UnknownModel(f"Unknown model: {', '.join(unknown)}", details={"models": unknown})

    words = analysis.words_in(body.text)
    stats = analysis.text_stats(body.text, words)
    u16 = utf16_offsets(body.text)
    outcomes = await asyncio.gather(
        *(
            _analyze_one(registry, m, body.text, words, body.include_tokens, u16)
            for m in body.models
        )
    )

    insights: InsightsOut | None = None
    if body.include_insights:
        for result, attributed, tokens in outcomes:
            if attributed is None or tokens is None:
                continue
            insights = InsightsOut(
                model_id=result.model_id,
                expensive_words=[
                    ExpensiveWordOut(**vars_(e)) for e in analysis.expensive_words(attributed)
                ],
                repeated_phrases=[
                    RepeatedPhraseOut(
                        **{
                            **vars_(p),
                            "first_start": u16[p.first_start],
                            "first_end": u16[p.first_end],
                        }
                    )
                    for p in analysis.repeated_phrases(body.text, words, tokens)
                ],
                words_exact=sum(1 for a in attributed if not a.shared),
                words_shared=sum(1 for a in attributed if a.shared),
            )
            break

    return AnalyzeOut(
        stats=TextStatsOut(**vars_(stats)),
        results=[o[0] for o in outcomes],
        insights=insights,
    )


def vars_(obj: object) -> dict[str, object]:
    """Fields of a slotted dataclass as a dict."""
    return {name: getattr(obj, name) for name in obj.__slots__}  # type: ignore[attr-defined]
