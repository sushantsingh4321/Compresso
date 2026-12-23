from __future__ import annotations

import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, Query

from app.api.deps import DbSession
from app.core.errors import ErrorResponse, Forbidden
from app.models import User
from app.modules.admin import service
from app.modules.admin.schemas import (
    AdminOverviewOut,
    AdminUserListOut,
    AdminUserOut,
    AdminUserUpdate,
    AuditListOut,
)
from app.modules.auth.deps import CurrentUser


async def require_admin(user: CurrentUser) -> User:
    """A signed-in administrator. API keys never reach these routes."""
    if not user.is_admin:
        raise Forbidden("Administrators only.", code="not_admin")
    return user


Admin = Annotated[User, Depends(require_admin)]

router = APIRouter(prefix="/admin", tags=["admin"])

ERRORS: dict[int | str, dict[str, object]] = {
    401: {"model": ErrorResponse},
    403: {"model": ErrorResponse},
    404: {"model": ErrorResponse},
    409: {"model": ErrorResponse},
    422: {"model": ErrorResponse},
}


@router.get("/overview", response_model=AdminOverviewOut, responses=ERRORS)
async def overview(_: Admin, db: DbSession) -> AdminOverviewOut:
    """Counts across the server: users, plans, saved results, keys, this month's usage."""
    return await service.overview(db)


@router.get("/users", response_model=AdminUserListOut, responses=ERRORS)
async def list_users(
    _: Admin,
    db: DbSession,
    query: Annotated[str | None, Query(max_length=120)] = None,
    limit: Annotated[int, Query(ge=1, le=100)] = 25,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> AdminUserListOut:
    """Accounts, newest first, filtered by email or name. Metadata only."""
    return await service.list_users(db, query, limit, offset)


@router.patch("/users/{user_id}", response_model=AdminUserOut, responses=ERRORS)
async def update_user(
    user_id: uuid.UUID, body: AdminUserUpdate, admin: Admin, db: DbSession
) -> AdminUserOut:
    """Suspend or reactivate an account, or change its workspace's plan. Audited."""
    return await service.update_user(db, admin, user_id, body)


@router.get("/audit", response_model=AuditListOut, responses=ERRORS)
async def audit(
    _: Admin,
    db: DbSession,
    limit: Annotated[int, Query(ge=1, le=100)] = 50,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> AuditListOut:
    return await service.audit(db, limit, offset)
