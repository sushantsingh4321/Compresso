from __future__ import annotations

import base64
import hashlib
from urllib.parse import parse_qs, urlsplit

import httpx
import pytest
from fastapi import FastAPI
from httpx import AsyncClient
from pydantic import SecretStr

from app.modules.auth import oauth
from tests.conftest import PASSWORD


class FakeProvider:
    """Stands in for Google and GitHub over httpx.MockTransport."""

    def __init__(self) -> None:
        self.google = {
            "sub": "g-1",
            "email": "new@example.com",
            "email_verified": True,
            "name": "New Person",
        }
        self.github_user = {
            "id": 42,
            "login": "octo",
            "name": None,
            "avatar_url": "https://a/x.png",
        }
        self.github_emails = [
            {"email": "old@example.com", "primary": False, "verified": True},
            {"email": "octo@example.com", "primary": True, "verified": True},
        ]
        self.token_requests: list[dict[str, list[str]]] = []
        self.token_status = 200

    def handler(self, request: httpx.Request) -> httpx.Response:
        url = str(request.url)
        if url in (
            "https://oauth2.googleapis.com/token",
            "https://github.com/login/oauth/access_token",
        ):
            self.token_requests.append(parse_qs(request.content.decode()))
            if self.token_status != 200:
                return httpx.Response(self.token_status, json={"error": "invalid_grant"})
            return httpx.Response(200, json={"access_token": "at", "token_type": "bearer"})
        assert request.headers["Authorization"] == "Bearer at"
        if url == "https://openidconnect.googleapis.com/v1/userinfo":
            return httpx.Response(200, json=self.google)
        if url == "https://api.github.com/user":
            return httpx.Response(200, json=self.github_user)
        if url == "https://api.github.com/user/emails":
            return httpx.Response(200, json=self.github_emails)
        return httpx.Response(404)


@pytest.fixture
def provider(app: FastAPI) -> FakeProvider:
    s = app.state.settings
    s.oauth_google_client_id = "gid"
    s.oauth_google_client_secret = SecretStr("gsecret")
    s.oauth_github_client_id = "hid"
    s.oauth_github_client_secret = SecretStr("hsecret")
    fake = FakeProvider()
    app.state.oauth_http = httpx.AsyncClient(transport=httpx.MockTransport(fake.handler))
    return fake


async def _flow(
    client: AsyncClient, name: str, next_path: str | None = None, **cb: str
) -> httpx.Response:
    params = {"next": next_path} if next_path else {}
    start = await client.get(f"/api/v1/auth/oauth/{name}/start", params=params)
    assert start.status_code == 307, start.text
    q = parse_qs(urlsplit(start.headers["location"]).query)
    query = {"code": "the-code", "state": q["state"][0], **cb}
    return await client.get(f"/api/v1/auth/oauth/{name}/callback", params=query)


def _error(r: httpx.Response) -> str | None:
    return parse_qs(urlsplit(r.headers["location"]).query).get("oauth_error", [None])[0]


async def test_providers_unconfigured_by_default(client: AsyncClient) -> None:
    r = await client.get("/api/v1/auth/oauth/providers")
    assert r.json() == {
        "providers": [
            {"id": "google", "name": "Google", "configured": False},
            {"id": "github", "name": "GitHub", "configured": False},
        ]
    }
    r = await client.get("/api/v1/auth/oauth/google/start")
    assert r.status_code == 404 and r.json()["error"]["code"] == "oauth_not_configured"
    assert (await client.get("/api/v1/auth/oauth/myspace/start")).status_code == 404


async def test_start_uses_pkce_and_signed_state(
    client: AsyncClient, provider: FakeProvider
) -> None:
    r = await client.get("/api/v1/auth/oauth/google/start", params={"next": "//evil.example"})
    loc = urlsplit(r.headers["location"])
    assert (
        f"{loc.scheme}://{loc.netloc}{loc.path}" == "https://accounts.google.com/o/oauth2/v2/auth"
    )
    q = parse_qs(loc.query)
    assert q["client_id"] == ["gid"] and q["code_challenge_method"] == ["S256"]
    assert q["redirect_uri"] == ["http://localhost:3000/api/v1/auth/oauth/google/callback"]
    cookie = client.cookies.get(oauth.STATE_COOKIE)
    assert cookie
    secret = client._transport.app.state.settings.session_secret.get_secret_value()  # type: ignore[attr-defined]
    data = oauth.read_state(cookie, "google", q["state"][0], secret)
    assert data["n"] == "/workspace"  # unsafe next replaced
    challenge = (
        base64.urlsafe_b64encode(hashlib.sha256(data["v"].encode()).digest()).rstrip(b"=").decode()
    )
    assert q["code_challenge"] == [challenge]


async def test_google_sign_up_then_sign_in(client: AsyncClient, provider: FakeProvider) -> None:
    r = await _flow(client, "google", "/workspace/history")
    assert r.status_code == 303
    assert r.headers["location"] == "http://localhost:3000/workspace/history"
    me = (await client.get("/api/v1/auth/me")).json()
    assert me["user"]["email"] == "new@example.com" and me["user"]["email_verified"] is True
    assert me["user"]["display_name"] == "New Person"
    [req] = provider.token_requests
    assert (
        req["code"] == ["the-code"] and req["client_secret"] == ["gsecret"] and req["code_verifier"]
    )
    assert oauth.STATE_COOKIE not in client.cookies

    await client.post("/api/v1/auth/logout")
    assert (await client.get("/api/v1/auth/me")).status_code == 401
    r = await _flow(client, "google")
    assert r.headers["location"] == "http://localhost:3000/workspace"
    assert (await client.get("/api/v1/auth/me")).json()["user"]["id"] == me["user"]["id"]
    methods = (await client.get("/api/v1/auth/oauth/linked")).json()
    assert methods["has_password"] is False and [m["provider"] for m in methods["linked"]] == [
        "google"
    ]
    # The only sign-in method cannot be removed.
    r = await client.delete("/api/v1/auth/oauth/google")
    assert r.status_code == 409


async def test_github_uses_primary_verified_email(
    client: AsyncClient, provider: FakeProvider
) -> None:
    r = await _flow(client, "github")
    assert _error(r) is None
    me = (await client.get("/api/v1/auth/me")).json()["user"]
    assert me["email"] == "octo@example.com" and me["display_name"] == "octo"


async def test_existing_email_is_not_taken_over(
    client: AsyncClient, provider: FakeProvider
) -> None:
    await client.post(
        "/api/v1/auth/signup", json={"email": "new@example.com", "password": PASSWORD}
    )
    await client.post("/api/v1/auth/logout")
    r = await _flow(client, "google")
    assert r.headers["location"].startswith("http://localhost:3000/login?")
    assert _error(r) == "account_exists"
    assert (await client.get("/api/v1/auth/me")).status_code == 401


async def test_signed_in_user_links_and_unlinks(
    authed: AsyncClient, provider: FakeProvider
) -> None:
    provider.google["email"] = "different@example.com"
    r = await _flow(authed, "google", "/workspace/settings")
    assert r.headers["location"] == "http://localhost:3000/workspace/settings"
    me = (await authed.get("/api/v1/auth/me")).json()["user"]
    assert me["email"] == "tok@example.com"
    linked = (await authed.get("/api/v1/auth/oauth/linked")).json()
    assert linked["has_password"] is True and linked["linked"][0]["provider"] == "google"
    assert (await authed.delete("/api/v1/auth/oauth/google")).status_code == 204
    assert (await authed.delete("/api/v1/auth/oauth/google")).status_code == 404


async def test_identity_linked_elsewhere_is_refused(
    client: AsyncClient, provider: FakeProvider
) -> None:
    await _flow(client, "google")  # creates new@example.com, linked to g-1
    await client.post("/api/v1/auth/logout")
    await client.post(
        "/api/v1/auth/signup", json={"email": "second@example.com", "password": PASSWORD}
    )
    r = await _flow(client, "google")
    assert _error(r) == "identity_in_use"
    assert r.headers["location"].startswith("http://localhost:3000/workspace/settings?")


@pytest.mark.parametrize(
    ("setup", "code"),
    [
        ("unverified", "no_verified_email"),
        ("token_fails", "provider_error"),
        ("denied", "denied"),
        ("bad_state", "state_mismatch"),
    ],
)
async def test_failures_redirect_with_a_code(
    client: AsyncClient, provider: FakeProvider, setup: str, code: str
) -> None:
    extra: dict[str, str] = {}
    if setup == "unverified":
        provider.google["email_verified"] = False
    elif setup == "token_fails":
        provider.token_status = 400
    elif setup == "denied":
        extra = {"error": "access_denied"}
    elif setup == "bad_state":
        extra = {"state": "forged"}
    r = await _flow(client, "google", **extra)
    assert r.status_code == 303 and _error(r) == code
    assert (await client.get("/api/v1/auth/me")).status_code == 401


async def test_callback_without_the_state_cookie(
    client: AsyncClient, provider: FakeProvider
) -> None:
    r = await client.get("/api/v1/auth/oauth/google/callback", params={"code": "c", "state": "s"})
    assert _error(r) == "state_mismatch"
    assert provider.token_requests == []


def test_state_expires(monkeypatch: pytest.MonkeyPatch) -> None:
    state, _, cookie = oauth.new_state("google", "/workspace", "s" * 32)
    assert oauth.read_state(cookie, "google", state, "s" * 32)["n"] == "/workspace"
    with pytest.raises(oauth.OAuthFailure, match="state_mismatch"):
        oauth.read_state(cookie, "github", state, "s" * 32)
    with pytest.raises(oauth.OAuthFailure, match="state_mismatch"):
        oauth.read_state(cookie, "google", state, "t" * 32)
    real = oauth.time.time
    monkeypatch.setattr(oauth.time, "time", lambda: real() + oauth.STATE_TTL_SECONDS + 1)
    with pytest.raises(oauth.OAuthFailure, match="state_expired"):
        oauth.read_state(cookie, "google", state, "s" * 32)


def test_safe_next() -> None:
    assert oauth.safe_next("/workspace/history?x=1") == "/workspace/history?x=1"
    for bad in (None, "", "https://evil.example", "//evil.example", "/\\evil.example", "workspace"):
        assert oauth.safe_next(bad) == "/workspace"
