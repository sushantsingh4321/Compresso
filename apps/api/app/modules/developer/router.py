from __future__ import annotations

import uuid
from typing import Annotated

from fastapi import APIRouter, Query

from app.api.deps import DbSession, SettingsDep
from app.core.errors import ErrorResponse
from app.modules.auth.deps import CurrentUser
from app.modules.auth.service import personal_workspace
from app.modules.developer import keys, usage
from app.modules.developer.schemas import (
    ApiKeyListOut,
    ApiKeyOut,
    CreatedKeyOut,
    CreateKeyRequest,
    UsageOut,
)

# Key management takes a browser session only (CurrentUser): an API key cannot create keys.
router = APIRouter(prefix="/developer", tags=["developer"])

ERRORS: dict[int | str, dict[str, object]] = {
    401: {"model": ErrorResponse},
    404: {"model": ErrorResponse},
    409: {"model": ErrorResponse},
    422: {"model": ErrorResponse},
}


@router.get("/keys", response_model=ApiKeyListOut, responses=ERRORS)
async def list_keys(user: CurrentUser, db: DbSession, settings: SettingsDep) -> ApiKeyListOut:
    workspace = await personal_workspace(db, user)
    return ApiKeyListOut(
        items=[keys.key_out(k) for k in await keys.list_keys(db, workspace)],
        max_active=settings.api_keys_per_workspace,
    )


@router.post("/keys", response_model=CreatedKeyOut, status_code=201, responses=ERRORS)
async def create_key(
    body: CreateKeyRequest, user: CurrentUser, db: DbSession, settings: SettingsDep
) -> CreatedKeyOut:
    """Create a key. The full key is in this response only; store it somewhere safe."""
    workspace = await personal_workspace(db, user)
    return await keys.create_key(
        db,
        user,
        workspace,
        body,
        settings.session_secret.get_secret_value(),
        settings.api_keys_per_workspace,
    )


@router.post("/keys/{key_id}/revoke", response_model=ApiKeyOut, responses=ERRORS)
async def revoke_key(key_id: uuid.UUID, user: CurrentUser, db: DbSession) -> ApiKeyOut:
    """Revoke a key immediately. Requests with it then return 401 `api_key_revoked`."""
    workspace = await personal_workspace(db, user)
    return keys.key_out(await keys.revoke_key(db, workspace, key_id))


@router.get("/usage", response_model=UsageOut, responses=ERRORS)
async def get_usage(
    user: CurrentUser,
    db: DbSession,
    settings: SettingsDep,
    days: Annotated[int, Query(ge=1, le=90)] = 30,
) -> UsageOut:
    """Requests made with this workspace's API keys, by day, endpoint and key (UTC days)."""
    workspace = await personal_workspace(db, user)
    await usage.purge_old(db, workspace, settings.api_usage_retention_days)
    return await usage.summary(db, workspace, min(days, settings.api_usage_retention_days))
