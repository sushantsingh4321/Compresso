from __future__ import annotations

import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator

PASSWORD_MIN = 12
PASSWORD_MAX = 128


class SignupRequest(BaseModel):
    email: EmailStr
    password: str = Field(min_length=PASSWORD_MIN, max_length=PASSWORD_MAX)
    display_name: str | None = Field(default=None, max_length=120)
    #: Required while signups are invite-only (GET /auth/signup-mode).
    invite_code: str | None = Field(default=None, max_length=100)

    @field_validator("display_name")
    @classmethod
    def _strip_name(cls, value: str | None) -> str | None:
        if value is None:
            return None
        value = value.strip()
        return value or None


class LoginRequest(BaseModel):
    email: EmailStr
    password: str = Field(min_length=1, max_length=PASSWORD_MAX)


class UserOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    email: str
    display_name: str | None
    avatar_url: str | None
    email_verified: bool
    is_admin: bool
    created_at: datetime


class WorkspaceOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    name: str
    workspace_type: str
    plan: str
    created_at: datetime


class SessionOut(BaseModel):
    user: UserOut
    workspace: WorkspaceOut


class OAuthProviderOut(BaseModel):
    id: str
    name: str
    #: False until the server has this provider's client id and secret.
    configured: bool


class OAuthProvidersOut(BaseModel):
    providers: list[OAuthProviderOut]


class LinkedAccountOut(BaseModel):
    provider: str
    linked_at: datetime


class SignInMethodsOut(BaseModel):
    has_password: bool
    linked: list[LinkedAccountOut]
