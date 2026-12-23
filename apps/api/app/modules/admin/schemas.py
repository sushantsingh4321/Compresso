from __future__ import annotations

import uuid
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field

from app.modules.plans.schemas import PlanOut


class AdminOverviewOut(BaseModel):
    users: int
    active_users: int
    suspended_users: int
    admins: int
    new_users_30d: int
    workspaces_by_plan: dict[str, int]
    saved_results: int
    active_api_keys: int
    #: UTC month, YYYY-MM.
    period: str
    #: Uses of each metered feature this month across all workspaces (counts of requests).
    usage_this_period: dict[str, int]
    #: Every plan an administrator can assign, including unlisted ones.
    plans: list[PlanOut]


class AdminUserOut(BaseModel):
    id: uuid.UUID
    email: str
    display_name: str | None
    status: str
    is_admin: bool
    email_verified: bool
    created_at: datetime
    workspace_id: uuid.UUID | None
    plan: str | None
    saved_results: int
    usage_this_period: int


class AdminUserListOut(BaseModel):
    items: list[AdminUserOut]
    total: int


class AdminUserUpdate(BaseModel):
    status: Literal["active", "suspended"] | None = None
    plan: str | None = Field(default=None, max_length=32)


class AuditEventOut(BaseModel):
    id: uuid.UUID
    created_at: datetime
    actor_user_id: uuid.UUID | None
    actor_email: str | None
    action: str
    target_type: str
    target_id: str
    details: dict[str, object]


class AuditListOut(BaseModel):
    items: list[AuditEventOut]
    total: int
