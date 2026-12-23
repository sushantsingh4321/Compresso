from __future__ import annotations

import uuid
from datetime import date, datetime

from pydantic import BaseModel, Field, field_validator


class CreateKeyRequest(BaseModel):
    name: str = Field(min_length=1, max_length=80)
    #: Days until the key stops working; null for no expiry.
    expires_in_days: int | None = Field(default=None, ge=1, le=3650)

    @field_validator("name")
    @classmethod
    def _strip(cls, v: str) -> str:
        v = " ".join(v.split())
        if not v:
            raise ValueError("Name cannot be blank.")
        return v


class ApiKeyOut(BaseModel):
    id: uuid.UUID
    name: str
    prefix: str
    created_at: datetime
    expires_at: datetime | None
    last_used_at: datetime | None
    revoked_at: datetime | None
    status: str  # active | expired | revoked


class CreatedKeyOut(ApiKeyOut):
    #: The full key. Returned only in this response; Compresso stores a hash.
    secret: str


class ApiKeyListOut(BaseModel):
    items: list[ApiKeyOut]
    max_active: int


class DayUsage(BaseModel):
    day: date
    requests: int
    errors: int


class EndpointUsage(BaseModel):
    method: str
    endpoint: str
    requests: int
    errors: int
    average_ms: float


class KeyUsage(BaseModel):
    #: Null for requests made with a key that has since been deleted with its account data.
    key_id: uuid.UUID | None
    name: str | None
    prefix: str | None
    requests: int
    errors: int


class UsageOut(BaseModel):
    days: int
    since: datetime
    requests: int
    #: Responses with status 400 or above.
    errors: int
    rate_limited: int
    by_day: list[DayUsage]
    by_endpoint: list[EndpointUsage]
    by_key: list[KeyUsage]
