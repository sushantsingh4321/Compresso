from __future__ import annotations

import enum
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field, field_validator


class ProviderName(enum.StrEnum):
    ANTHROPIC = "anthropic"


class SetCredentialRequest(BaseModel):
    api_key: str = Field(min_length=20, max_length=400)

    @field_validator("api_key")
    @classmethod
    def _strip(cls, value: str) -> str:
        return value.strip()


class CredentialOut(BaseModel):
    provider: ProviderName
    #: "active": stored and readable. "unreadable": stored, but the server can no longer
    #: decrypt it (its master key was removed); add the key again. "none": not added.
    status: Literal["active", "unreadable", "none"]
    #: The key's last four characters. The key itself is never returned.
    hint: str | None
    created_at: datetime | None
    updated_at: datetime | None
    #: What the key is used for in Compresso.
    used_for: list[str]


class CredentialsOut(BaseModel):
    #: False when the server has no COMPRESSO_CREDENTIALS_SECRET: keys cannot be added.
    enabled: bool
    items: list[CredentialOut]
