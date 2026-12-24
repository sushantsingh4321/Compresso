"""Optimization pipeline: propose edits, measure them, verify, rank candidates."""

from __future__ import annotations

import asyncio

import structlog

from app.core.config import Settings
from app.core.rate_limit import RateLimiter
from app.modules.optimization import engine
from app.modules.optimization.engine import Edit
from app.modules.optimization.llm import LLMError, Rewriter
from app.modules.optimization.llm import ReviewOut as LLMReview
from app.modules.optimization.protect import Mode, protected_spans
from app.modules.optimization.rules import CATEGORY_LABELS, Level, rules_for
from app.modules.optimization.schemas import (
    CandidateOut,
    CapabilitiesOut,
    CategoryCheckOut,
    EditOut,
    KeySource,
    LevelOut,
    LLMAvailabilityOut,
    LLMStatusOut,
    MeasurementOut,
    OptimizeOut,
    OptimizeRequest,
    ReviewIssueOut,
    ReviewOut,
    VerificationOut,
    VerifyOut,
    VerifyRequest,
)
from app.modules.tokenization.base import (
    CountKind,
    Tokenizer,
    TokenizerFailed,
    TokenizerUnavailable,
)
from app.modules.tokenization.registry import MODELS, TOKENIZERS, ModelSpec, TokenizerRegistry
from app.modules.tokenization.schemas import ResultError
from app.modules.tokenization.service import UnknownModel, utf16_offsets
from app.modules.verification.check import DISCLAIMER, Status, Verification, compare

log = structlog.get_logger(__name__)


class Meter:
    """Counts tokens with one tokenizer, remembering texts it has already counted."""

    def __init__(self, tokenizer: Tokenizer, local: bool) -> None:
        self.tokenizer = tokenizer
        self.local = local
        self._cache: dict[str, int] = {}

    async def count(self, text: str) -> int:
        if not text:
            return 0
        if text not in self._cache:
            self._cache[text] = (await self.tokenizer.tokenize(text)).count
        return self._cache[text]

    async def count_or_none(self, text: str) -> int | None:
        try:
            return await self.count(text)
        except (TokenizerUnavailable, TokenizerFailed) as exc:
            log.warning("count_failed", tokenizer=self.tokenizer.id, code=exc.code)
            return None

    async def edit_savings(self, text: str, edit: Edit) -> int:
        """Tokens saved by one edit, measured on the sentence around it."""
        ws, we = engine.window(text, edit.start, edit.end)
        before = await self.count(text[ws:we])
        after = await self.count(engine.apply_in(text, ws, we, edit))
        return before - after


async def _best_replacement(meter: Meter, text: str, edit: Edit) -> int:
    """Tokens the edit saves. With alternatives (ordered from the most common sense),
    the first replacement that saves tokens with this tokenizer is kept."""
    first = edit.replacement
    for option in [first, *edit.alternatives]:
        edit.replacement = option
        saved = await meter.edit_savings(text, edit)
        if saved > 0:
            return saved
    edit.replacement = first
    return 0


def _model(model_id: str) -> ModelSpec:
    if model_id not in MODELS:
        raise UnknownModel(f"Unknown model: {model_id}", details={"models": [model_id]})
    return MODELS[model_id]


def verification_out(v: Verification) -> VerificationOut:
    return VerificationOut(
        verdict=v.verdict,
        disclaimer=DISCLAIMER,
        checks=[
            CategoryCheckOut(
                category=c.kind,
                label=c.label,
                status=c.status,
                original_count=c.original_count,
                optimized_count=c.optimized_count,
                missing=c.missing,
                added=c.added,
                fewer=c.fewer,
            )
            for c in v.categories
            if c.original_count or c.optimized_count
        ],
        issues=v.issues,
    )


def review_out(model: str, r: LLMReview) -> ReviewOut:
    return ReviewOut(
        model=model,
        equivalent=r.equivalent and not r.issues,
        issues=[ReviewIssueOut(**i.model_dump()) for i in r.issues],
    )


def _edit_out(prefix: str, i: int, e: Edit, saved: int | None, u16: list[int]) -> EditOut:
    return EditOut(
        id=f"{prefix}{i}",
        start=u16[e.start],
        end=u16[e.end],
        original=e.original,
        replacement=e.replacement,
        source=e.source,
        category=e.category,
        category_label=CATEGORY_LABELS[e.category],
        level=e.level,
        rule_id=e.rule_id,
        reason=e.reason,
        tokens_saved=saved,
        issues=e.issues,
        needs_review=e.needs_review,
        default_accepted=e.default_accepted,
    )


async def _candidate(
    text: str,
    edits: list[Edit],
    savings: list[int | None],
    meter: Meter | None,
    prefix: str,
    u16: list[int],
) -> CandidateOut:
    accepted = [e for e in edits if e.default_accepted]
    result = engine.apply(text, accepted)
    verification = await asyncio.to_thread(compare, text, result)
    token_count = await meter.count_or_none(result) if meter else None
    return CandidateOut(
        source="llm" if prefix == "l" else "rules",
        text=result,
        token_count=token_count,
        edits=[
            _edit_out(prefix, i, e, s, u16)
            for i, (e, s) in enumerate(zip(edits, savings, strict=True))
        ],
        verification=verification_out(verification),
    )


async def _meter_for(
    registry: TokenizerRegistry, model: ModelSpec, text: str
) -> tuple[Meter | None, int | None, MeasurementOut]:
    spec = TOKENIZERS[model.tokenizer_id]
    meter = Meter(registry.adapter(model), local=spec.count_kind is CountKind.EXACT_LOCAL)
    try:
        original_tokens = await meter.count(text)
    except TokenizerUnavailable as exc:
        return (
            None,
            None,
            MeasurementOut(
                status="unavailable", error=ResultError(code=exc.code, message=exc.message)
            ),
        )
    except TokenizerFailed as exc:
        return (
            None,
            None,
            MeasurementOut(status="error", error=ResultError(code=exc.code, message=exc.message)),
        )
    return meter, original_tokens, MeasurementOut(status="ok")


NO_KEY = "Claude rewriting needs an Anthropic API key: add yours in Settings."


def llm_availability(rewriter: Rewriter | None, key: KeySource = "server") -> LLMAvailabilityOut:
    if rewriter is None:
        return LLMAvailabilityOut(available=False, model=None, key="none", detail=NO_KEY)
    whose = "your Anthropic key" if key == "workspace" else "the server's Anthropic key"
    return LLMAvailabilityOut(
        available=True,
        model=rewriter.model,
        key=key,
        detail=f"Sends the text to Anthropic for a rewrite and a meaning review, with {whose}.",
    )


def capabilities(
    rewriter: Rewriter | None, settings: Settings, key: KeySource = "server"
) -> CapabilitiesOut:
    return CapabilitiesOut(
        modes=list(Mode),
        levels=[
            LevelOut(id=lv, rules=len({r.id for m in Mode for r in rules_for(m, lv)}))
            for lv in Level
        ],
        llm=llm_availability(rewriter, key),
        llm_max_chars=settings.optimizer_llm_max_chars,
        max_chars=settings.analyze_max_chars,
    )


async def _llm_gate(
    rewriter: Rewriter | None, text_len: int, settings: Settings, limiter: RateLimiter, key: str
) -> LLMStatusOut | None:
    """Why the model will not be called, or None if it can be."""
    if rewriter is None:
        return LLMStatusOut(
            status="not_configured",
            model=None,
            detail=NO_KEY,
        )
    if text_len > settings.optimizer_llm_max_chars:
        return LLMStatusOut(
            status="too_long",
            model=rewriter.model,
            detail=f"Claude rewriting takes up to {settings.optimizer_llm_max_chars:,} characters.",
        )
    if not await limiter.hit(key):
        return LLMStatusOut(
            status="rate_limited",
            model=rewriter.model,
            detail="Too many Claude requests. Wait a minute and try again.",
        )
    return None


def _select(candidates: list[CandidateOut]) -> tuple[int, str]:
    def viable(c: CandidateOut) -> bool:
        # A model rewrite with a flagged edit is only partly applied, which may not read
        # coherently, so it is offered for review but never recommended.
        partial = c.source == "llm" and any(e.issues for e in c.edits)
        return (
            not partial
            and c.verification.verdict is not Status.FAILED
            and (c.review is None or c.review.equivalent)
        )

    options = [i for i, c in enumerate(candidates) if viable(c)]
    if not options:
        return 0, "No result passed every check. The rule-based result is shown for review."
    if len(options) == 1:
        if len(candidates) == 1:
            return options[0], "Rule-based result."
        return options[0], "The only result that passed every check."
    if any(candidates[i].token_count is None for i in options):
        return options[0], "Token counts are unavailable, so the deterministic result is preferred."
    best = min(options, key=lambda i: (candidates[i].token_count or 0, i))
    return best, "Fewest tokens among the results that passed every check."


async def optimize(
    registry: TokenizerRegistry,
    rewriter: Rewriter | None,
    settings: Settings,
    llm_limiter: RateLimiter,
    user_key: str,
    mode: Mode,
    body: OptimizeRequest,
) -> OptimizeOut:
    model = _model(body.model)
    spec = TOKENIZERS[model.tokenizer_id]
    text = body.text
    u16 = utf16_offsets(text)

    (proposed, failed_check), (meter, original_tokens, measurement) = await asyncio.gather(
        asyncio.to_thread(engine.propose, text, mode, body.level),
        _meter_for(registry, model, text),
    )

    # Keep only edits that actually save tokens with this tokenizer.
    rule_edits: list[Edit] = []
    rule_savings: list[int | None] = []
    skipped_no_savings = 0
    for edit in proposed:
        if meter and meter.local:
            saved = await _best_replacement(meter, text, edit)
            if saved <= 0:
                skipped_no_savings += 1
                continue
            rule_savings.append(saved)
        elif edit.needs_review:
            # A dictionary swap is only worth suggesting when its saving is measured.
            continue
        else:
            rule_savings.append(None)
        rule_edits.append(edit)

    candidates = [await _candidate(text, rule_edits, rule_savings, meter, "r", u16)]

    llm_status: LLMStatusOut
    if not body.use_llm:
        llm_status = LLMStatusOut(
            status="not_requested", model=rewriter.model if rewriter else None
        )
    elif (
        gate := await _llm_gate(rewriter, len(text), settings, llm_limiter, user_key)
    ) is not None:
        llm_status = gate
    else:
        assert rewriter is not None
        llm_candidate, llm_status = await _llm_candidate(
            rewriter, text, mode, body.level, meter, u16
        )
        if llm_candidate is not None:
            candidates.append(llm_candidate)

    selected, reason = _select(candidates)
    return OptimizeOut(
        mode=mode,
        level=body.level,
        model_id=model.id,
        tokenizer_id=spec.id,
        count_kind=spec.count_kind,
        measurement=measurement,
        original_tokens=original_tokens,
        candidates=candidates,
        selected=selected,
        selection_reason=reason,
        llm=llm_status,
        skipped_no_savings=skipped_no_savings,
        skipped_failed_check=failed_check,
    )


async def _llm_candidate(
    rewriter: Rewriter,
    text: str,
    mode: Mode,
    level: Level,
    meter: Meter | None,
    u16: list[int],
) -> tuple[CandidateOut | None, LLMStatusOut]:
    keep = [text[s.start : s.end] for s in protected_spans(text, mode)]
    try:
        rewritten = await rewriter.rewrite(text, mode, level, keep)
    except LLMError as exc:
        return None, LLMStatusOut(
            status="failed",
            model=rewriter.model,
            error=ResultError(code=exc.code, message=exc.message),
        )
    edits = await asyncio.to_thread(engine.diff_edits, text, rewritten, mode)
    savings: list[int | None] = []
    for edit in edits:
        savings.append(await meter.edit_savings(text, edit) if meter and meter.local else None)
    candidate = await _candidate(text, edits, savings, meter, "l", u16)
    if any(not e.safe for e in edits):
        candidate.notes.append(
            "Edits that failed a check start rejected, so this result may read unevenly until "
            "you review them."
        )
    detail: str | None = None
    try:
        review = await rewriter.review(text, candidate.text, mode)
        candidate.review = review_out(rewriter.model, review)
    except LLMError as exc:
        detail = f"The meaning review failed: {exc.message}"
        candidate.notes.append(detail)
    return candidate, LLMStatusOut(status="used", model=rewriter.model, detail=detail)


async def verify(
    registry: TokenizerRegistry,
    rewriter: Rewriter | None,
    settings: Settings,
    llm_limiter: RateLimiter,
    user_key: str,
    body: VerifyRequest,
) -> VerifyOut:
    model = _model(body.model) if body.model else None
    verification = await asyncio.to_thread(compare, body.original, body.optimized)

    original_tokens = optimized_tokens = None
    measurement: MeasurementOut | None = None
    if model is not None:
        meter, original_tokens, measurement = await _meter_for(registry, model, body.original)
        if meter is not None:
            try:
                optimized_tokens = await meter.count(body.optimized) if body.optimized else 0
            except (TokenizerUnavailable, TokenizerFailed) as exc:
                original_tokens = None
                measurement = MeasurementOut(
                    status="error", error=ResultError(code=exc.code, message=exc.message)
                )

    review: ReviewOut | None = None
    llm_status: LLMStatusOut
    if not body.use_llm:
        llm_status = LLMStatusOut(
            status="not_requested", model=rewriter.model if rewriter else None
        )
    elif (
        gate := await _llm_gate(rewriter, len(body.original), settings, llm_limiter, user_key)
    ) is not None:
        llm_status = gate
    else:
        assert rewriter is not None
        try:
            review = review_out(
                rewriter.model, await rewriter.review(body.original, body.optimized, body.mode)
            )
            llm_status = LLMStatusOut(status="used", model=rewriter.model)
        except LLMError as exc:
            llm_status = LLMStatusOut(
                status="failed",
                model=rewriter.model,
                error=ResultError(code=exc.code, message=exc.message),
            )

    return VerifyOut(
        verification=verification_out(verification),
        model_id=model.id if model else None,
        count_kind=TOKENIZERS[model.tokenizer_id].count_kind if model else None,
        measurement=measurement,
        original_tokens=original_tokens,
        optimized_tokens=optimized_tokens,
        review=review,
        llm=llm_status,
    )
