from __future__ import annotations

from datetime import date
from typing import Literal

from pydantic import BaseModel, Field, field_validator

from app.modules.tokenization.base import CountKind
from app.modules.tokenization.registry import Provider
from app.modules.tokenization.schemas import ResultError

MAX_COMPARE_MODELS = 24


class PriceOut(BaseModel):
    """USD per million text tokens, as listed by the provider."""

    input_per_mtok: float
    output_per_mtok: float
    source: str
    checked_on: date
    note: str | None
    #: Prompts longer than this many tokens are billed at the tier prices.
    tier_above_tokens: int | None
    tier_input_per_mtok: float | None
    tier_output_per_mtok: float | None


class ModelPriceOut(BaseModel):
    model_id: str
    display_name: str
    provider: Provider
    price: PriceOut | None
    #: Why there is no price, when ``price`` is null.
    no_price_reason: str | None


class PricingOut(BaseModel):
    models: list[ModelPriceOut]


class CompareRequest(BaseModel):
    original: str = Field(min_length=1)
    #: Optional: counts and costs of a rewrite next to the original.
    optimized: str | None = None
    models: list[str] = Field(min_length=1, max_length=MAX_COMPARE_MODELS)

    @field_validator("models")
    @classmethod
    def _unique(cls, value: list[str]) -> list[str]:
        if len(set(value)) != len(value):
            raise ValueError("models must not contain duplicates")
        return value


class CompareRow(BaseModel):
    model_id: str
    display_name: str
    provider: Provider
    tokenizer_id: str
    count_kind: CountKind
    status: Literal["ok", "unavailable", "error"]
    error: ResultError | None = None
    original_tokens: int | None = None
    optimized_tokens: int | None = None
    price: PriceOut | None
    no_price_reason: str | None
    #: USD to send each text once as input, at the listed price.
    original_input_cost: float | None = None
    optimized_input_cost: float | None = None


class CompareOut(BaseModel):
    rows: list[CompareRow]
