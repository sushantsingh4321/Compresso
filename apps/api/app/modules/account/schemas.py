from __future__ import annotations

from pydantic import BaseModel, Field

RETENTION_MAX_DAYS = 3650


class PrivacySettingsOut(BaseModel):
    #: Saved results older than this are deleted; null keeps them until you delete them.
    history_retention_days: int | None
    saved_runs: int
    projects: int
    #: Whether deleting the account asks for the password (accounts with one) or the email.
    has_password: bool


class PrivacySettingsIn(BaseModel):
    history_retention_days: int | None = Field(ge=1, le=RETENTION_MAX_DAYS)


class DeleteAccountRequest(BaseModel):
    #: Must equal the account's email.
    confirm_email: str = Field(min_length=1, max_length=320)
    #: Required when the account has a password.
    password: str | None = Field(default=None, max_length=128)
