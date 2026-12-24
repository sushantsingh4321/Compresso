"""OAuth 2.0 sign-in (authorization code with PKCE) for Google and GitHub.

The state, PKCE verifier and return path live in a short-lived cookie signed with
the session secret, so nothing is stored server-side before the callback.
"""

from __future__ import annotations

import base64
import hashlib
import hmac
import json
import secrets
import time
from dataclasses import dataclass
from typing import Any
from urllib.parse import urlencode

import httpx
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings
from app.models import OAuthAccount, User, UserStatus, Workspace, WorkspaceType
from app.modules.beta import invites

STATE_COOKIE = "compresso_oauth"
STATE_TTL_SECONDS = 600
COOKIE_PATH = "/api/v1/auth/oauth"


@dataclass(frozen=True)
class Provider:
    id: str
    name: str
    authorize_url: str
    token_url: str
    scope: str


PROVIDERS: dict[str, Provider] = {
    "google": Provider(
        id="google",
        name="Google",
        authorize_url="https://accounts.google.com/o/oauth2/v2/auth",
        token_url="https://oauth2.googleapis.com/token",  # noqa: S106
        scope="openid email profile",
    ),
    "github": Provider(
        id="github",
        name="GitHub",
        authorize_url="https://github.com/login/oauth/authorize",
        token_url="https://github.com/login/oauth/access_token",  # noqa: S106
        scope="read:user user:email",
    ),
}


class OAuthFailure(Exception):
    """Ends the flow; the browser is sent back to the sign-in page with this code."""

    def __init__(self, code: str) -> None:
        super().__init__(code)
        self.code = code


@dataclass(frozen=True)
class Identity:
    subject: str
    email: str | None
    email_verified: bool
    name: str | None
    avatar_url: str | None


def credentials(settings: Settings, provider: str) -> tuple[str, str] | None:
    cid = getattr(settings, f"oauth_{provider}_client_id", None)
    secret = getattr(settings, f"oauth_{provider}_client_secret", None)
    if not cid or secret is None or not secret.get_secret_value():
        return None
    return cid, secret.get_secret_value()


def redirect_uri(settings: Settings, provider: str) -> str:
    return f"{settings.public_web_url.rstrip('/')}{COOKIE_PATH}/{provider}/callback"


def safe_next(value: str | None) -> str:
    """Only same-site paths: a leading slash, not '//' or '/\\' (scheme-relative)."""
    if not value or not value.startswith("/") or value.startswith(("//", "/\\")):
        return "/workspace"
    return value[:512]


def _b64(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode()


def _sign(payload: str, secret: str) -> str:
    return _b64(hmac.new(secret.encode(), payload.encode(), hashlib.sha256).digest())


def new_state(
    provider: str, next_path: str, secret: str, invite: str | None = None
) -> tuple[str, str, str]:
    """Return (state, code_challenge, cookie value)."""
    state = secrets.token_urlsafe(32)
    verifier = secrets.token_urlsafe(48)
    challenge = _b64(hashlib.sha256(verifier.encode()).digest())
    data: dict[str, Any] = {
        "p": provider,
        "s": state,
        "v": verifier,
        "n": next_path,
        "t": int(time.time()),
    }
    if invite:
        data["i"] = invite
    body = json.dumps(data, separators=(",", ":"))
    payload = _b64(body.encode())
    return state, challenge, f"{payload}.{_sign(payload, secret)}"


def read_state(cookie: str | None, provider: str, state: str | None, secret: str) -> dict[str, Any]:
    if not cookie or not state or "." not in cookie:
        raise OAuthFailure("state_mismatch")
    payload, signature = cookie.rsplit(".", 1)
    if not hmac.compare_digest(signature, _sign(payload, secret)):
        raise OAuthFailure("state_mismatch")
    try:
        data: dict[str, Any] = json.loads(
            base64.urlsafe_b64decode(payload + "=" * (-len(payload) % 4))
        )
    except ValueError as exc:
        raise OAuthFailure("state_mismatch") from exc
    if data.get("p") != provider or not hmac.compare_digest(str(data.get("s")), state):
        raise OAuthFailure("state_mismatch")
    if time.time() - int(data.get("t", 0)) > STATE_TTL_SECONDS:
        raise OAuthFailure("state_expired")
    return data


def authorize_url(settings: Settings, provider: Provider, state: str, challenge: str) -> str:
    creds = credentials(settings, provider.id)
    assert creds is not None
    params = {
        "client_id": creds[0],
        "redirect_uri": redirect_uri(settings, provider.id),
        "response_type": "code",
        "scope": provider.scope,
        "state": state,
        "code_challenge": challenge,
        "code_challenge_method": "S256",
    }
    if provider.id == "google":
        params["prompt"] = "select_account"
    return f"{provider.authorize_url}?{urlencode(params)}"


async def _json(response: httpx.Response) -> Any:
    if response.status_code >= 400:
        raise OAuthFailure("provider_error")
    try:
        return response.json()
    except ValueError as exc:
        raise OAuthFailure("provider_error") from exc


async def fetch_identity(
    http: httpx.AsyncClient, settings: Settings, provider: Provider, code: str, verifier: str
) -> Identity:
    creds = credentials(settings, provider.id)
    if creds is None:
        raise OAuthFailure("not_configured")
    try:
        token = await _json(
            await http.post(
                provider.token_url,
                data={
                    "grant_type": "authorization_code",
                    "code": code,
                    "redirect_uri": redirect_uri(settings, provider.id),
                    "client_id": creds[0],
                    "client_secret": creds[1],
                    "code_verifier": verifier,
                },
                headers={"Accept": "application/json"},
            )
        )
        access = token.get("access_token") if isinstance(token, dict) else None
        if not access:
            raise OAuthFailure("exchange_failed")
        auth = {"Authorization": f"Bearer {access}", "Accept": "application/json"}
        if provider.id == "google":
            info = await _json(
                await http.get("https://openidconnect.googleapis.com/v1/userinfo", headers=auth)
            )
            return Identity(
                subject=str(info["sub"]),
                email=info.get("email"),
                email_verified=bool(info.get("email_verified")),
                name=info.get("name"),
                avatar_url=info.get("picture"),
            )
        user = await _json(await http.get("https://api.github.com/user", headers=auth))
        emails = await _json(await http.get("https://api.github.com/user/emails", headers=auth))
        primary = (
            next((e for e in emails if e.get("primary") and e.get("verified")), None)
            if isinstance(emails, list)
            else None
        )
        return Identity(
            subject=str(user["id"]),
            email=primary["email"] if primary else None,
            email_verified=primary is not None,
            name=user.get("name") or user.get("login"),
            avatar_url=user.get("avatar_url"),
        )
    except httpx.HTTPError as exc:
        raise OAuthFailure("provider_unreachable") from exc
    except (KeyError, TypeError) as exc:
        raise OAuthFailure("provider_error") from exc


async def resolve_user(
    db: AsyncSession,
    provider: str,
    identity: Identity,
    signed_in: User | None,
    *,
    invite_only: bool = False,
    invite_code: str | None = None,
) -> User:
    """Find, link or create the account for a provider identity.

    - A linked identity signs in its user.
    - A signed-in user links a new identity to their own account.
    - Otherwise an existing account with the same email is NOT linked automatically:
      the person must sign in with their password first and link from Settings.
      This stops a provider account from taking over a password account.
    - Otherwise a new account is created from a verified email.
    """
    link = await db.scalar(
        select(OAuthAccount).where(
            OAuthAccount.provider == provider, OAuthAccount.provider_user_id == identity.subject
        )
    )
    if link is not None:
        if signed_in is not None and signed_in.id != link.user_id:
            raise OAuthFailure("identity_in_use")
        user = await db.get(User, link.user_id)
        if user is None:
            raise OAuthFailure("provider_error")
        if user.status != UserStatus.ACTIVE:
            raise OAuthFailure("account_inactive")
        return user

    if signed_in is not None:
        db.add(
            OAuthAccount(user_id=signed_in.id, provider=provider, provider_user_id=identity.subject)
        )
        await db.flush()
        return signed_in

    if not identity.email or not identity.email_verified:
        raise OAuthFailure("no_verified_email")
    email = identity.email.strip().lower()
    if await db.scalar(select(User.id).where(User.email == email)) is not None:
        raise OAuthFailure("account_exists")
    invite = None
    if invite_only:
        try:
            invite = await invites.redeem(db, invite_code, email)
        except invites.InviteRequired as exc:
            raise OAuthFailure("invite_required") from exc
        except invites.InviteInvalid as exc:
            raise OAuthFailure("invite_invalid") from exc
    user = User(
        email=email,
        password_hash=None,
        display_name=identity.name[:120] if identity.name else None,
        avatar_url=identity.avatar_url
        if identity.avatar_url and len(identity.avatar_url) <= 2048
        else None,
        email_verified=True,
        invite_id=invite.id if invite else None,
    )
    db.add_all(
        [
            user,
            Workspace(owner=user, name="Personal", workspace_type=WorkspaceType.PERSONAL),
        ]
    )
    await db.flush()
    db.add(OAuthAccount(user_id=user.id, provider=provider, provider_user_id=identity.subject))
    await db.flush()
    return user
