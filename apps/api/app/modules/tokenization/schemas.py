from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field, field_validator

from app.modules.tokenization.base import CountKind
from app.modules.tokenization.registry import Availability, Provider

MAX_MODELS_PER_REQUEST = 8


class TokenizerOut(BaseModel):
    id: str
    display_name: str
    implementation: str
    count_kind: CountKind
    provides_ids: bool
    provides_boundaries: bool
    source: str


class ModelOut(BaseModel):
    id: str
    display_name: str
    provider: Provider
    tokenizer_id: str
    count_kind: CountKind
    availability: Availability
    availability_detail: str | None


class ModelsOut(BaseModel):
    models: list[ModelOut]
    tokenizers: list[TokenizerOut]


class AnalyzeRequest(BaseModel):
    text: str = Field(min_length=1)
    models: list[str] = Field(min_length=1, max_length=MAX_MODELS_PER_REQUEST)
    #: Return every token with its ID and boundaries (for the token microscope).
    include_tokens: bool = True
    #: Expensive words and repeated phrases (computed from the first model's tokens).
    include_insights: bool = True

    @field_validator("models")
    @classmethod
    def _unique(cls, value: list[str]) -> list[str]:
        if len(set(value)) != len(value):
            raise ValueError("models must not contain duplicates")
        return value


class TextStatsOut(BaseModel):
    #: User-perceived characters (grapheme clusters).
    characters: int
    code_points: int
    words: int
    #: Rule-based: counts terminal punctuation followed by whitespace.
    sentences: int
    lines: int


class TokenOut(BaseModel):
    """A token. ``start``/``end`` are offsets in UTF-16 code units into the request text."""

    i: int
    id: int | None
    start: int
    end: int
    partial: bool = False
    bytes_hex: str | None = None


class WordOut(BaseModel):
    start: int
    end: int
    token_start: int
    token_end: int
    shared: bool


class ExpensiveWordOut(BaseModel):
    text: str
    occurrences: int
    tokens_min: int
    tokens_max: int
    tokens_total: int
    exact: bool


class RepeatedPhraseOut(BaseModel):
    text: str
    occurrences: int
    tokens_per_occurrence: int
    repeat_tokens: int
    first_start: int
    first_end: int


class InsightsOut(BaseModel):
    model_id: str
    expensive_words: list[ExpensiveWordOut]
    repeated_phrases: list[RepeatedPhraseOut]
    words_exact: int
    words_shared: int


class ResultError(BaseModel):
    code: str
    message: str


class ModelResult(BaseModel):
    model_id: str
    tokenizer_id: str
    status: Literal["ok", "unavailable", "error"]
    count_kind: CountKind
    token_count: int | None = None
    #: Present when requested and the tokenizer exposes exact boundaries.
    tokens: list[TokenOut] | None = None
    words: list[WordOut] | None = None
    boundaries_available: bool = False
    error: ResultError | None = None
    notes: list[str] = Field(default_factory=list)


class AnalyzeOut(BaseModel):
    #: Unit of every character offset in this response.
    offset_encoding: Literal["utf-16"] = "utf-16"
    stats: TextStatsOut
    results: list[ModelResult]
    #: Insights for the first model whose boundaries are available, if any.
    insights: InsightsOut | None
