"""API key creation, lookup and the Principal (who is calling) dependency."""

from __future__ import annotations

import hashlib
import hmac
import secrets
import uuid
from dataclasses import dataclass
from datetime import timedelta
from typing import Annotated

from fastapi import Depends, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import DbSession, SettingsDep
from app.core.errors import Conflict, NotAuthenticated, NotFound, RateLimited
from app.core.rate_limit import RateLimiter
from app.models import ApiKey, User, UserStatus, Workspace
from app.models._mixins import as_utc, utcnow
from app.modules.auth.deps import get_current_user
from app.modules.auth.service import personal_workspace
from app.modules.developer.schemas import ApiKeyOut, CreatedKeyOut, CreateKeyRequest
from app.modules.plans.metering import consume
from app.modules.plans.plans import Metric

KEY_PREFIX = "cmp_"
_TOUCH_INTERVAL = timedelta(minutes=1)

bearer = HTTPBearer(
    auto_error=False,
    scheme_name="ApiKey",
    description="A Compresso API key: `Authorization: Bearer cmp_…` (Developer API page).",
)


class InvalidApiKey(NotAuthenticated):
    code = "invalid_api_key"


def hash_key(key: str, secret: str) -> str:
    return hmac.new(secret.encode(), b"api-key:" + key.encode(), hashlib.sha256).hexdigest()


def new_key() -> str:
    return KEY_PREFIX + secrets.token_urlsafe(32)


def status_of(key: ApiKey) -> str:
    if key.revoked_at is not None:
        return "revoked"
    if key.expires_at is not None and as_utc(key.expires_at) <= utcnow():
        return "expired"
    return "active"


def key_out(key: ApiKey) -> ApiKeyOut:
    return ApiKeyOut(
        id=key.id,
        name=key.name,
        prefix=key.prefix,
        created_at=as_utc(key.created_at),
        expires_at=as_utc(key.expires_at) if key.expires_at else None,
        last_used_at=as_utc(key.last_used_at) if key.last_used_at else None,
        revoked_at=as_utc(key.revoked_at) if key.revoked_at else None,
        status=status_of(key),
    )


async def list_keys(db: AsyncSession, workspace: Workspace) -> list[ApiKey]:
    return list(
        await db.scalars(
            select(ApiKey)
            .where(ApiKey.workspace_id == workspace.id)
            .order_by(ApiKey.created_at.desc())
        )
    )


async def create_key(
    db: AsyncSession,
    user: User,
    workspace: Workspace,
    body: CreateKeyRequest,
    secret: str,
    limit: int,
) -> CreatedKeyOut:
    now = utcnow()
    active = [k for k in await list_keys(db, workspace) if status_of(k) == "active"]
    if len(active) >= limit:
        raise Conflict(
            f"A workspace can have at most {limit} active keys. Revoke one first.",
            code="too_many_keys",
        )
    raw = new_key()
    key = ApiKey(
        workspace_id=workspace.id,
        created_by=user.id,
        name=body.name,
        prefix=raw[: len(KEY_PREFIX) + 6],
        key_hash=hash_key(raw, secret),
        created_at=now,
        expires_at=now + timedelta(days=body.expires_in_days) if body.expires_in_days else None,
    )
    db.add(key)
    await db.commit()
    await db.refresh(key)
    return CreatedKeyOut(**key_out(key).model_dump(), secret=raw)


async def revoke_key(db: AsyncSession, workspace: Workspace, key_id: uuid.UUID) -> ApiKey:
    key = await db.get(ApiKey, key_id)
    if key is None or key.workspace_id != workspace.id:
        raise NotFound("This key does not exist.")
    if key.revoked_at is None:
        key.revoked_at = utcnow()
        await db.commit()
    return key


async def active_key_count(db: AsyncSession, workspace: Workspace) -> int:
    return int(
        await db.scalar(
            select(func.count())
            .select_from(ApiKey)
            .where(ApiKey.workspace_id == workspace.id, ApiKey.revoked_at.is_(None))
        )
        or 0
    )


@dataclass(frozen=True)
class Principal:
    """Who is calling: a signed-in browser session, or an API key."""

    user: User
    api_key: ApiKey | None = None

    @property
    def rate_key(self) -> str:
        return f"key:{self.api_key.id}" if self.api_key else f"user:{self.user.id}"


async def _from_key(request: Request, db: AsyncSession, raw: str, secret: str) -> Principal:
    if not raw.startswith(KEY_PREFIX):
        raise InvalidApiKey("That is not a Compresso API key.")
    key = await db.scalar(select(ApiKey).where(ApiKey.key_hash == hash_key(raw, secret)))
    if key is None:
        raise InvalidApiKey("Unknown API key.")
    state = status_of(key)
    if state != "active":
        raise InvalidApiKey(f"This API key is {state}.", code=f"api_key_{state}")
    workspace = await db.get(Workspace, key.workspace_id)
    user = await db.get(User, workspace.owner_user_id) if workspace else None
    if user is None or user.status != UserStatus.ACTIVE:
        raise InvalidApiKey("The account that owns this key is not active.")

    limiter: RateLimiter = request.app.state.api_key_limiter
    request.state.api_usage = {"key_id": key.id, "workspace_id": key.workspace_id}
    if not await limiter.hit(f"key:{key.id}"):
        raise RateLimited("Too many requests for this API key. Wait a minute and try again.")
    if workspace is not None:
        await consume(db, workspace, Metric.API_REQUEST)
    now = utcnow()
    if key.last_used_at is None or now - as_utc(key.last_used_at) > _TOUCH_INTERVAL:
        key.last_used_at = now
        await db.commit()
    return Principal(user=user, api_key=key)


async def get_principal(
    request: Request,
    db: DbSession,
    settings: SettingsDep,
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer)],
) -> Principal:
    """An API key in Authorization takes precedence; otherwise the session cookie."""
    if credentials is not None:
        return await _from_key(
            request, db, credentials.credentials, settings.session_secret.get_secret_value()
        )
    if request.headers.get("authorization"):
        raise InvalidApiKey("Use `Authorization: Bearer <api key>`.")
    return Principal(user=await get_current_user(request, db, settings))


CurrentPrincipal = Annotated[Principal, Depends(get_principal)]


async def workspace_of(db: AsyncSession, principal: Principal) -> Workspace:
    """The workspace a request acts for: the key's, or the user's personal one."""
    if principal.api_key is not None:
        workspace = await db.get(Workspace, principal.api_key.workspace_id)
        if workspace is not None:
            return workspace
    return await personal_workspace(db, principal.user)
