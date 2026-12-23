"""Token counts and input costs of a text, and its rewrite, across models."""

from __future__ import annotations

import asyncio

from app.modules.optimization.service import Meter
from app.modules.pricing.prices import NO_PRICE_REASON, PRICES, Price
from app.modules.pricing.schemas import (
    CompareOut,
    CompareRequest,
    CompareRow,
    ModelPriceOut,
    PriceOut,
    PricingOut,
)
from app.modules.tokenization.base import CountKind, TokenizerFailed, TokenizerUnavailable
from app.modules.tokenization.registry import MODELS, TOKENIZERS, ModelSpec, TokenizerRegistry
from app.modules.tokenization.schemas import ResultError
from app.modules.tokenization.service import UnknownModel


def price_out(price: Price | None) -> PriceOut | None:
    if price is None:
        return None
    return PriceOut(
        input_per_mtok=float(price.input_per_mtok),
        output_per_mtok=float(price.output_per_mtok),
        source=price.source,
        checked_on=price.checked_on,
        note=price.note,
        tier_above_tokens=price.tier.above_tokens if price.tier else None,
        tier_input_per_mtok=float(price.tier.input_per_mtok) if price.tier else None,
        tier_output_per_mtok=float(price.tier.output_per_mtok) if price.tier else None,
    )


def no_price_reason(model: ModelSpec) -> str | None:
    return None if model.id in PRICES else NO_PRICE_REASON[model.provider.value]


def pricing() -> PricingOut:
    return PricingOut(
        models=[
            ModelPriceOut(
                model_id=m.id,
                display_name=m.display_name,
                provider=m.provider,
                price=price_out(PRICES.get(m.id)),
                no_price_reason=no_price_reason(m),
            )
            for m in MODELS.values()
        ]
    )


def input_cost(model_id: str, tokens: int | None) -> float | None:
    price = PRICES.get(model_id)
    if price is None or tokens is None:
        return None
    return float(price.input_cost(tokens))


async def compare(registry: TokenizerRegistry, body: CompareRequest) -> CompareOut:
    unknown = [m for m in body.models if m not in MODELS]
    if unknown:
        raise UnknownModel(f"Unknown model: {', '.join(unknown)}", details={"models": unknown})

    # Models that share a local tokenizer share one meter, so each text is counted once.
    meters: dict[int, Meter] = {}

    def meter_for(model: ModelSpec) -> Meter:
        adapter = registry.adapter(model)
        key = id(adapter)
        if key not in meters:
            local = TOKENIZERS[model.tokenizer_id].count_kind is CountKind.EXACT_LOCAL
            meters[key] = Meter(adapter, local)
        return meters[key]

    async def row(model: ModelSpec) -> CompareRow:
        spec = TOKENIZERS[model.tokenizer_id]
        base = CompareRow(
            model_id=model.id,
            display_name=model.display_name,
            provider=model.provider,
            tokenizer_id=spec.id,
            count_kind=spec.count_kind,
            status="ok",
            price=price_out(PRICES.get(model.id)),
            no_price_reason=no_price_reason(model),
        )
        meter = meter_for(model)
        try:
            base.original_tokens = await meter.count(body.original)
            if body.optimized is not None:
                base.optimized_tokens = await meter.count(body.optimized)
        except TokenizerUnavailable as exc:
            base.status = "unavailable"
            base.error = ResultError(code=exc.code, message=exc.message)
            base.original_tokens = base.optimized_tokens = None
            return base
        except TokenizerFailed as exc:
            base.status = "error"
            base.error = ResultError(code=exc.code, message=exc.message)
            base.original_tokens = base.optimized_tokens = None
            return base
        base.original_input_cost = input_cost(model.id, base.original_tokens)
        base.optimized_input_cost = input_cost(model.id, base.optimized_tokens)
        return base

    rows = await asyncio.gather(*(row(MODELS[m]) for m in body.models))
    return CompareOut(rows=list(rows))
