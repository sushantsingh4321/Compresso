from __future__ import annotations

from typing import Annotated
from urllib.parse import urlencode

import httpx
from fastapi import APIRouter, Query, Request, Response
from fastapi.responses import RedirectResponse
from sqlalchemy import delete, select

from app.api.deps import DbSession, SettingsDep
from app.core.config import Settings
from app.core.errors import AppError, Conflict, ErrorResponse, NotFound
from app.models import OAuthAccount, User
from app.models._mixins import as_utc
from app.modules.auth import oauth, service
from app.modules.auth.deps import CurrentUser
from app.modules.auth.router import _check_rate, _client_ip, _set_session_cookie
from app.modules.auth.schemas import (
    LinkedAccountOut,
    OAuthProviderOut,
    OAuthProvidersOut,
    SignInMethodsOut,
)

router = APIRouter(prefix="/auth/oauth", tags=["auth"])


class OAuthNotConfigured(AppError):
    status_code = 404
    code = "oauth_not_configured"


def _provider(provider: str) -> oauth.Provider:
    p = oauth.PROVIDERS.get(provider)
    if p is None:
        raise NotFound("Unknown sign-in provider.")
    return p


def _http(request: Request) -> httpx.AsyncClient:
    client: httpx.AsyncClient | None = request.app.state.oauth_http
    if client is None:
        client = httpx.AsyncClient(timeout=10.0)
        request.app.state.oauth_http = client
    return client


def _web(settings: Settings, path: str) -> str:
    return f"{settings.public_web_url.rstrip('/')}{path}"


def _clear_state(response: Response, settings: Settings) -> None:
    response.delete_cookie(
        oauth.STATE_COOKIE,
        path=oauth.COOKIE_PATH,
        httponly=True,
        secure=settings.session_cookie_secure,
        samesite="lax",
    )


def _fail(settings: Settings, code: str, linking: bool) -> RedirectResponse:
    target = "/workspace/settings" if linking else "/login"
    response = RedirectResponse(_web(settings, f"{target}?{urlencode({'oauth_error': code})}"), 303)
    _clear_state(response, settings)
    return response


async def _signed_in(request: Request, db: DbSession, settings: Settings) -> User | None:
    token = request.cookies.get(settings.session_cookie_name)
    if not token:
        return None
    session = await service.resolve_session(
        db, token=token, secret=settings.session_secret.get_secret_value()
    )
    return await db.get(User, session.user_id) if session else None


@router.get("/providers", response_model=OAuthProvidersOut)
async def providers(settings: SettingsDep) -> OAuthProvidersOut:
    """Sign-in providers and whether this server has credentials for each."""
    return OAuthProvidersOut(
        providers=[
            OAuthProviderOut(
                id=p.id, name=p.name, configured=oauth.credentials(settings, p.id) is not None
            )
            for p in oauth.PROVIDERS.values()
        ]
    )


@router.get("/linked", response_model=SignInMethodsOut, responses={401: {"model": ErrorResponse}})
async def linked(user: CurrentUser, db: DbSession) -> SignInMethodsOut:
    rows = await db.scalars(
        select(OAuthAccount).where(OAuthAccount.user_id == user.id).order_by(OAuthAccount.provider)
    )
    return SignInMethodsOut(
        has_password=user.password_hash is not None,
        linked=[
            LinkedAccountOut(provider=r.provider, linked_at=as_utc(r.created_at)) for r in rows
        ],
    )


@router.get(
    "/{provider}/start",
    status_code=307,
    responses={307: {"description": "Redirect to the provider"}, 404: {"model": ErrorResponse}},
)
async def start(
    provider: str,
    request: Request,
    settings: SettingsDep,
    next: Annotated[str | None, Query(max_length=512)] = None,
    invite: Annotated[str | None, Query(max_length=100)] = None,
) -> RedirectResponse:
    """Begin sign-in (or linking, when signed in) with a provider."""
    p = _provider(provider)
    if oauth.credentials(settings, p.id) is None:
        raise OAuthNotConfigured(f"{p.name} sign-in is not configured on this server.")
    await _check_rate(request, f"oauth:{_client_ip(request)}")
    secret = settings.session_secret.get_secret_value()
    state, challenge, cookie = oauth.new_state(p.id, oauth.safe_next(next), secret, invite)
    response = RedirectResponse(oauth.authorize_url(settings, p, state, challenge), 307)
    response.set_cookie(
        oauth.STATE_COOKIE,
        cookie,
        max_age=oauth.STATE_TTL_SECONDS,
        path=oauth.COOKIE_PATH,
        httponly=True,
        secure=settings.session_cookie_secure,
        samesite="lax",
    )
    return response


@router.get(
    "/{provider}/callback",
    status_code=303,
    responses={303: {"description": "Back to the web app, signed in or with oauth_error"}},
)
async def callback(
    provider: str,
    request: Request,
    db: DbSession,
    settings: SettingsDep,
    code: str | None = None,
    state: str | None = None,
    error: str | None = None,
) -> RedirectResponse:
    p = _provider(provider)
    signed_in = await _signed_in(request, db, settings)
    linking = signed_in is not None
    secret = settings.session_secret.get_secret_value()
    try:
        data = oauth.read_state(request.cookies.get(oauth.STATE_COOKIE), p.id, state, secret)
        if error:
            raise oauth.OAuthFailure("denied" if error == "access_denied" else "provider_error")
        if not code:
            raise oauth.OAuthFailure("provider_error")
        identity = await oauth.fetch_identity(_http(request), settings, p, code, str(data["v"]))
        user = await oauth.resolve_user(
            db,
            p.id,
            identity,
            signed_in,
            invite_only=settings.signup_mode == "invite",
            invite_code=data.get("i"),
        )
    except oauth.OAuthFailure as exc:
        await db.rollback()
        return _fail(settings, exc.code, linking)

    response = RedirectResponse(_web(settings, str(data["n"])), 303)
    if not linking:
        token, _ = await service.start_session(
            db, user=user, secret=secret, ttl_hours=settings.session_ttl_hours
        )
        _set_session_cookie(response, settings, token)
    await db.commit()
    _clear_state(response, settings)
    return response


@router.delete(
    "/{provider}",
    status_code=204,
    responses={
        401: {"model": ErrorResponse},
        404: {"model": ErrorResponse},
        409: {"model": ErrorResponse},
    },
)
async def unlink(provider: str, user: CurrentUser, db: DbSession) -> Response:
    """Remove a linked provider. Refused if it is the account's only way to sign in."""
    _provider(provider)
    rows = list(await db.scalars(select(OAuthAccount).where(OAuthAccount.user_id == user.id)))
    if not any(r.provider == provider for r in rows):
        raise NotFound("That provider is not linked.")
    if user.password_hash is None and len({r.provider for r in rows}) == 1:
        raise Conflict(
            "This is your only way to sign in, so it cannot be removed.", code="last_sign_in_method"
        )
    await db.execute(
        delete(OAuthAccount).where(
            OAuthAccount.user_id == user.id, OAuthAccount.provider == provider
        )
    )
    await db.commit()
    return Response(status_code=204)
