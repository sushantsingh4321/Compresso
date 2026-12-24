from __future__ import annotations

import uuid
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, EmailStr, Field, field_validator, model_validator

# --- invites ----------------------------------------------------------------------------

InviteStatus = Literal["active", "used", "expired", "revoked"]


class SignupModeOut(BaseModel):
    mode: Literal["open", "invite"]


class CreateInviteRequest(BaseModel):
    email: EmailStr | None = None
    note: str | None = Field(default=None, max_length=200)
    max_uses: int = Field(default=1, ge=1, le=1000)
    expires_in_days: int | None = Field(default=14, ge=1, le=365)


class InviteOut(BaseModel):
    id: uuid.UUID
    code_prefix: str
    email: str | None
    note: str | None
    max_uses: int
    uses: int
    status: InviteStatus
    expires_at: datetime | None
    revoked_at: datetime | None
    created_by_email: str | None
    created_at: datetime
    #: Accounts that signed up with this invite.
    accounts: int


class InviteCreatedOut(BaseModel):
    invite: InviteOut
    #: Shown once. Only a hash is stored.
    code: str
    link: str


class InviteListOut(BaseModel):
    items: list[InviteOut]


# --- feedback ---------------------------------------------------------------------------

FeedbackKind = Literal["bug", "idea", "general", "result"]
FeedbackStatus = Literal["new", "reviewed", "closed"]


class FeedbackRequest(BaseModel):
    kind: FeedbackKind
    message: str = Field(default="", max_length=4000)
    page: str | None = Field(default=None, max_length=200)
    #: For kind "result": did the optimized text keep the meaning?
    meaning: Literal["kept", "changed"] | None = None
    #: For kind "result": rule ids of the edits that changed the meaning.
    rule_ids: list[str] = Field(default_factory=list, max_length=50)
    mode: Literal["text", "prompt"] | None = None
    level: Literal["conservative", "balanced", "aggressive"] | None = None
    model_id: str | None = Field(default=None, max_length=64)
    #: Stored only when the user chose to include them.
    original_text: str | None = Field(default=None, max_length=100_000)
    optimized_text: str | None = Field(default=None, max_length=100_000)

    @field_validator("message")
    @classmethod
    def _strip(cls, value: str) -> str:
        return value.strip()

    @field_validator("rule_ids")
    @classmethod
    def _ids(cls, value: list[str]) -> list[str]:
        if any(len(v) > 64 for v in value):
            raise ValueError("rule ids are at most 64 characters")
        return sorted(set(value))

    @model_validator(mode="after")
    def _shape(self) -> FeedbackRequest:
        if self.kind == "result":
            if self.meaning is None:
                raise ValueError("result feedback needs 'meaning'")
        else:
            if len(self.message) < 3:
                raise ValueError("write a message of at least 3 characters")
            if self.meaning or self.rule_ids or self.original_text or self.optimized_text:
                raise ValueError("only result feedback carries a rating or texts")
        return self


class FeedbackOut(BaseModel):
    id: uuid.UUID
    kind: FeedbackKind
    message: str
    page: str | None
    meaning: Literal["kept", "changed"] | None
    rule_ids: list[str]
    mode: str | None
    level: str | None
    model_id: str | None
    includes_texts: bool
    status: FeedbackStatus
    created_at: datetime


class AdminFeedbackOut(FeedbackOut):
    user_email: str | None
    original_text: str | None
    optimized_text: str | None
    reviewed_at: datetime | None


class AdminFeedbackListOut(BaseModel):
    items: list[AdminFeedbackOut]
    total: int


class FeedbackUpdate(BaseModel):
    status: FeedbackStatus


# --- measured savings and accuracy ------------------------------------------------------


class SavingsGroupOut(BaseModel):
    key: str
    runs: int
    #: Different tokenizers count in different units, so token totals (and the total
    #: percentage) are given only when every run in the group used the same tokenizer.
    tokenizers: int
    original_tokens: int | None
    optimized_tokens: int | None
    #: Tokens saved over all runs, as a percentage of their original tokens.
    saved_percent: float | None
    median_percent: float | None
    p25_percent: float | None
    p75_percent: float | None
    #: Share of runs where the selected result saved nothing.
    no_savings_share: float | None


class SavedResultsOut(BaseModel):
    results: int
    #: Median of each saved result's own percentage saved (unitless, so tokenizers mix).
    median_percent: float | None


class SavingsOut(BaseModel):
    days: int
    since: datetime
    runs: int
    workspaces: int
    via_web: int
    via_api: int
    #: Runs counted exactly; only these are in the percentages.
    exact_runs: int
    estimated_runs: int
    unmeasured_runs: int
    claude_used: int
    overall: SavingsGroupOut
    by_level: list[SavingsGroupOut]
    by_mode: list[SavingsGroupOut]
    by_tokenizer: list[SavingsGroupOut]
    #: What users kept: results saved to history, with accepted edits only.
    saved_results: SavedResultsOut
    #: Set when more runs than the limit fall in the window; percentiles use the newest.
    truncated: bool


class RuleFlagOut(BaseModel):
    rule_id: str
    flags: int


class EvalChangeOut(BaseModel):
    change: str
    caught: int
    total: int


class EvalCaseOut(BaseModel):
    id: str
    original: str
    rewrite: str
    label: Literal["same", "changed"]
    change: str | None
    verdict: str
    issues: list[str]


class MeaningEvalOut(BaseModel):
    cases: int
    changed: int
    caught: int
    same: int
    false_alarms: int
    by_change: list[EvalChangeOut]
    wrong: list[EvalCaseOut]
    note: str


class AccuracyOut(BaseModel):
    days: int
    ratings: int
    kept: int
    changed: int
    flagged_rules: list[RuleFlagOut]
    evaluation: MeaningEvalOut


# --- onboarding -------------------------------------------------------------------------

StepId = Literal["analyze", "optimize", "save", "compare", "project", "api_key", "provider_key"]


class OnboardingStepOut(BaseModel):
    id: StepId
    done: bool
    optional: bool = False


class OnboardingOut(BaseModel):
    dismissed: bool
    steps: list[OnboardingStepOut]


class OnboardingUpdate(BaseModel):
    dismissed: bool
