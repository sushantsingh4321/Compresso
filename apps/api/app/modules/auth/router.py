from __future__ import annotations

from fastapi import APIRouter, Request, Response, status

from app.api.deps import DbSession, SettingsDep
from app.core.config import Settings
from app.core.errors import ErrorResponse, RateLimited
from app.core.rate_limit import RateLimiter
from app.modules.auth import service
from app.modules.auth.deps import CurrentUser
from app.modules.auth.schemas import (
    LoginRequest,
    SessionOut,
    SignupRequest,
    UserOut,
    WorkspaceOut,
)
from app.modules.beta import invites

router = APIRouter(prefix="/auth", tags=["auth"])

_ERRORS: dict[int | str, dict[str, object]] = {
    401: {"model": ErrorResponse},
    409: {"model": ErrorResponse},
    422: {"model": ErrorResponse},
    429: {"model": ErrorResponse},
}


def _client_ip(request: Request) -> str:
    # Behind the ALB / Next.js rewrite the real IP is in X-Forwarded-For; the trusted
    # proxy configuration is set at deployment (Phase 7). Until then use the peer.
    return request.client.host if request.client else "unknown"


async def _check_rate(request: Request, key: str) -> None:
    limiter: RateLimiter = request.app.state.auth_limiter
    if not await limiter.hit(key):
        raise RateLimited("Too many attempts. Wait a few minutes and try again.")


def _set_session_cookie(response: Response, settings: Settings, token: str) -> None:
    response.set_cookie(
        key=settings.session_cookie_name,
        value=token,
        max_age=settings.session_ttl_hours * 3600,
        httponly=True,
        secure=settings.session_cookie_secure,
        samesite="lax",
        path="/",
    )


@router.post(
    "/signup", response_model=SessionOut, status_code=status.HTTP_201_CREATED, responses=_ERRORS
)
async def signup(
    body: SignupRequest, request: Request, response: Response, db: DbSession, settings: SettingsDep
) -> SessionOut:
    await _check_rate(request, f"signup:{_client_ip(request)}")
    invite = None
    if settings.signup_mode == "invite":
        invite = await invites.redeem(db, body.invite_code, body.email)
    user, workspace = await service.create_account(
        db, email=body.email, password=body.password, display_name=body.display_name
    )
    if invite is not None:
        user.invite_id = invite.id
    token, _ = await service.start_session(
        db,
        user=user,
        secret=settings.session_secret.get_secret_value(),
        ttl_hours=settings.session_ttl_hours,
    )
    await db.commit()
    _set_session_cookie(response, settings, token)
    return SessionOut(
        user=UserOut.model_validate(user), workspace=WorkspaceOut.model_validate(workspace)
    )


@router.post("/login", response_model=SessionOut, responses=_ERRORS)
async def login(
    body: LoginRequest, request: Request, response: Response, db: DbSession, settings: SettingsDep
) -> SessionOut:
    ip_key = f"login-ip:{_client_ip(request)}"
    account_key = f"login-account:{service.normalise_email(body.email)}"
    await _check_rate(request, ip_key)
    await _check_rate(request, account_key)
    user = await service.authenticate(db, email=body.email, password=body.password)
    await request.app.state.auth_limiter.reset(account_key)
    token, _ = await service.start_session(
        db,
        user=user,
        secret=settings.session_secret.get_secret_value(),
        ttl_hours=settings.session_ttl_hours,
    )
    await db.commit()
    workspace = await service.personal_workspace(db, user)
    _set_session_cookie(response, settings, token)
    return SessionOut(
        user=UserOut.model_validate(user), workspace=WorkspaceOut.model_validate(workspace)
    )


@router.post("/logout", status_code=status.HTTP_204_NO_CONTENT)
async def logout(request: Request, db: DbSession, settings: SettingsDep) -> Response:
    token = request.cookies.get(settings.session_cookie_name)
    if token:
        await service.revoke_session(
            db, token=token, secret=settings.session_secret.get_secret_value()
        )
        await db.commit()
    response = Response(status_code=status.HTTP_204_NO_CONTENT)
    response.delete_cookie(
        settings.session_cookie_name,
        path="/",
        httponly=True,
        secure=settings.session_cookie_secure,
        samesite="lax",
    )
    return response


@router.get("/me", response_model=SessionOut, responses={401: {"model": ErrorResponse}})
async def me(user: CurrentUser, db: DbSession) -> SessionOut:
    workspace = await service.personal_workspace(db, user)
    return SessionOut(
        user=UserOut.model_validate(user), workspace=WorkspaceOut.model_validate(workspace)
    )
