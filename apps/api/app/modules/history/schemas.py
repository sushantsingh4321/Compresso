from __future__ import annotations

import uuid
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field

from app.modules.optimization.protect import Mode
from app.modules.optimization.rules import Level
from app.modules.tokenization.base import CountKind
from app.modules.verification.check import Status


class SaveRunRequest(BaseModel):
    original: str = Field(min_length=1)
    optimized: str
    mode: Mode
    level: Level
    #: Model whose tokenizer measured the result; the server recounts with it.
    model: str
    source: Literal["rules", "llm"]
    edits_total: int = Field(ge=0)
    edits_accepted: int = Field(ge=0)
    project_id: uuid.UUID | None = None


class AssignProjectRequest(BaseModel):
    #: Null removes the run from its project.
    project_id: uuid.UUID | None


class RunSummaryOut(BaseModel):
    id: uuid.UUID
    created_at: datetime
    title: str
    mode: Mode
    level: Level
    source: Literal["rules", "llm"]
    model_id: str
    tokenizer_id: str
    count_kind: CountKind
    original_tokens: int | None
    optimized_tokens: int | None
    edits_total: int
    edits_accepted: int
    verdict: Status
    project_id: uuid.UUID | None
    #: Input cost saved by sending the result once instead of the original, at the
    #: model's listed price. Null when the model has no listed price or no counts.
    input_cost_saved: float | None


class RunOut(RunSummaryOut):
    original_text: str
    optimized_text: str


class RunListOut(BaseModel):
    items: list[RunSummaryOut]
    total: int


class ModelTotalsOut(BaseModel):
    """Totals for one model. Token totals are per model: tokenizers count differently."""

    model_id: str
    tokenizer_id: str
    count_kind: CountKind
    runs: int
    original_tokens: int
    optimized_tokens: int
    tokens_saved: int
    input_cost_saved: float | None


class HistorySummaryOut(BaseModel):
    runs: int
    #: Runs whose token counts are known.
    measured_runs: int
    #: Mean of each measured run's reduction (percent); unitless, so comparable across models.
    average_reduction_pct: float | None
    #: Sum over runs with a listed price.
    input_cost_saved: float
    runs_without_price: int
    by_model: list[ModelTotalsOut]
    last_run_at: datetime | None
