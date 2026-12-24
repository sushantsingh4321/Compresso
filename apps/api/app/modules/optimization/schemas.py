from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field

from app.modules.optimization.protect import Mode
from app.modules.optimization.rules import Category, Level
from app.modules.tokenization.base import CountKind
from app.modules.tokenization.schemas import ResultError
from app.modules.verification.check import Status
from app.modules.verification.facts import FactKind


class OptimizeRequest(BaseModel):
    text: str = Field(min_length=1)
    level: Level = Level.BALANCED
    #: The model whose tokenizer measures savings.
    model: str
    #: Also ask Claude for a rewrite. Sends the text to Anthropic.
    use_llm: bool = False


class CategoryCheckOut(BaseModel):
    category: FactKind
    label: str
    status: Status
    original_count: int
    optimized_count: int
    missing: list[str]
    added: list[str]
    fewer: list[str]


class VerificationOut(BaseModel):
    verdict: Status
    method: Literal["deterministic"] = "deterministic"
    disclaimer: str
    checks: list[CategoryCheckOut]
    issues: list[str]


class ReviewIssueOut(BaseModel):
    kind: str
    original: str
    rewritten: str
    explanation: str


class ReviewOut(BaseModel):
    """Semantic review of a rewrite by a separate Claude call."""

    model: str
    equivalent: bool
    issues: list[ReviewIssueOut]


class EditOut(BaseModel):
    """One change, against the original text (offsets in UTF-16 code units)."""

    id: str
    start: int
    end: int
    original: str
    replacement: str
    source: Literal["rules", "llm"]
    category: Category
    category_label: str
    level: Level | None
    rule_id: str | None
    reason: str
    #: Tokens this edit saves on its own, measured on the surrounding sentence with the
    #: request's tokenizer. Null when the tokenizer cannot measure it locally.
    tokens_saved: int | None
    #: Problems found when checking this edit on its own. Unsafe edits start rejected.
    issues: list[str]
    #: A suggestion whose fit depends on the sentence (a dictionary synonym): it starts
    #: rejected and is applied only when the user accepts it.
    needs_review: bool = False
    default_accepted: bool


class CandidateOut(BaseModel):
    source: Literal["rules", "llm"]
    #: The original with every default-accepted edit applied.
    text: str
    token_count: int | None
    edits: list[EditOut]
    verification: VerificationOut
    review: ReviewOut | None = None
    notes: list[str] = Field(default_factory=list)


class MeasurementOut(BaseModel):
    status: Literal["ok", "unavailable", "error"]
    error: ResultError | None = None


class LLMStatusOut(BaseModel):
    status: Literal["used", "not_requested", "not_configured", "too_long", "rate_limited", "failed"]
    model: str | None
    detail: str | None = None
    error: ResultError | None = None


class OptimizeOut(BaseModel):
    offset_encoding: Literal["utf-16"] = "utf-16"
    mode: Mode
    level: Level
    model_id: str
    tokenizer_id: str
    count_kind: CountKind
    measurement: MeasurementOut
    original_tokens: int | None
    candidates: list[CandidateOut]
    #: Index into ``candidates`` of the recommended result.
    selected: int
    selection_reason: str
    llm: LLMStatusOut
    #: Rule matches dropped because they did not save tokens with this tokenizer, or
    #: because checking them changed critical information.
    skipped_no_savings: int
    skipped_failed_check: int


class VerifyRequest(BaseModel):
    original: str = Field(min_length=1)
    optimized: str
    mode: Mode = Mode.TEXT
    #: Count both texts with this model's tokenizer.
    model: str | None = None
    #: Also ask Claude to review the meaning. Sends both texts to Anthropic.
    use_llm: bool = False


class VerifyOut(BaseModel):
    verification: VerificationOut
    model_id: str | None
    count_kind: CountKind | None
    measurement: MeasurementOut | None
    original_tokens: int | None
    optimized_tokens: int | None
    review: ReviewOut | None
    llm: LLMStatusOut


class LevelOut(BaseModel):
    id: Level
    rules: int


KeySource = Literal["workspace", "server", "none"]


class LLMAvailabilityOut(BaseModel):
    available: bool
    model: str | None
    #: Whose Anthropic key Claude calls use: your workspace's own (Settings), the
    #: server's, or none (Claude rewriting unavailable).
    key: KeySource = "none"
    detail: str


class CapabilitiesOut(BaseModel):
    modes: list[Mode]
    levels: list[LevelOut]
    llm: LLMAvailabilityOut
    llm_max_chars: int
    max_chars: int
