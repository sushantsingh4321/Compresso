from __future__ import annotations

import json

from fastapi import APIRouter, Request, Response

from app.api.deps import DbSession, SettingsDep
from app.core.errors import ErrorResponse, RateLimited
from app.core.rate_limit import RateLimiter
from app.models._mixins import utcnow
from app.modules.account import service
from app.modules.account.schemas import DeleteAccountRequest, PrivacySettingsIn, PrivacySettingsOut
from app.modules.auth.deps import CurrentUser
from app.modules.auth.service import personal_workspace

router = APIRouter(prefix="/account", tags=["account"])

ERRORS: dict[int | str, dict[str, object]] = {
    401: {"model": ErrorResponse},
    422: {"model": ErrorResponse},
}


@router.get("/privacy", response_model=PrivacySettingsOut, responses=ERRORS)
async def get_privacy(user: CurrentUser, db: DbSession) -> PrivacySettingsOut:
    workspace = await personal_workspace(db, user)
    await service.purge_expired(db, workspace)
    return await service.settings_out(db, user, workspace)


@router.put("/privacy", response_model=PrivacySettingsOut, responses=ERRORS)
async def set_privacy(
    body: PrivacySettingsIn, user: CurrentUser, db: DbSession
) -> PrivacySettingsOut:
    """Set how long saved results are kept. Results already older are deleted now."""
    workspace = await personal_workspace(db, user)
    await service.set_retention(db, workspace, body.history_retention_days)
    return await service.settings_out(db, user, workspace)


@router.get(
    "/export",
    responses={
        200: {"content": {"application/json": {}}, "description": "All your data"},
        **ERRORS,
    },
)
async def export_data(request: Request, user: CurrentUser, db: DbSession) -> Response:
    """Download everything Compresso stores about you as one JSON file."""
    limiter: RateLimiter = request.app.state.optimize_limiter
    if not await limiter.hit(f"export:{user.id}"):
        raise RateLimited("Too many requests. Wait a moment and try again.")
    await service.purge_expired(db, await personal_workspace(db, user))
    data = await service.export(db, user)
    name = f"compresso-export-{utcnow():%Y%m%d}.json"
    return Response(
        content=json.dumps(data, ensure_ascii=False, indent=2),
        media_type="application/json",
        headers={
            "Content-Disposition": f'attachment; filename="{name}"',
            "Cache-Control": "no-store",
        },
    )


@router.post("/delete", status_code=204, responses=ERRORS)
async def delete_account(
    body: DeleteAccountRequest, user: CurrentUser, db: DbSession, settings: SettingsDep
) -> Response:
    """Permanently delete your account, workspace, projects and saved results."""
    await service.delete_account(db, user, body)
    response = Response(status_code=204)
    response.delete_cookie(
        settings.session_cookie_name,
        path="/",
        httponly=True,
        secure=settings.session_cookie_secure,
        samesite="lax",
    )
    return response
