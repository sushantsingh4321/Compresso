"""Route-level security checks that cover every endpoint, including future ones."""

from __future__ import annotations

import re
import uuid

import pytest
from fastapi import FastAPI
from httpx import ASGITransport, AsyncClient

PUBLIC = {
    ("GET", "/api/v1/health/live"),
    ("GET", "/api/v1/health/ready"),
    ("GET", "/api/v1/models"),
    ("GET", "/api/v1/pricing"),
    ("GET", "/api/v1/optimize/capabilities"),
    ("POST", "/api/v1/auth/signup"),
    ("POST", "/api/v1/auth/login"),
    ("POST", "/api/v1/auth/logout"),
    ("GET", "/api/v1/auth/oauth/providers"),
    ("GET", "/api/v1/auth/signup-mode"),
    ("GET", "/api/v1/plans"),
    ("GET", "/api/v1/support"),
    ("POST", "/api/v1/client-errors"),
    ("GET", "/api/v1/auth/oauth/{provider}/start"),
    ("GET", "/api/v1/auth/oauth/{provider}/callback"),
}

#: The only routes an API key may call (docs/api/public-api.md).
KEY_ROUTES = {
    ("POST", "/api/v1/analyze"),
    ("POST", "/api/v1/optimize/text"),
    ("POST", "/api/v1/optimize/prompt"),
    ("POST", "/api/v1/verify"),
    ("POST", "/api/v1/compare"),
}


def routes(app: FastAPI) -> list[tuple[str, str]]:
    """Every API operation, from the OpenAPI document (which every route appears in)."""
    return [
        (method.upper(), path)
        for path, ops in app.openapi()["paths"].items()
        for method in ops
        if method.upper() in {"GET", "POST", "PUT", "PATCH", "DELETE"}
    ]


def concrete(path: str) -> str:
    return re.sub(
        r"\{(\w+)\}", lambda m: "google" if m.group(1) == "provider" else str(uuid.uuid4()), path
    )


def test_public_list_matches_real_routes(app: FastAPI) -> None:
    real = set(routes(app))
    assert PUBLIC <= real and KEY_ROUTES <= real


async def test_every_private_route_rejects_anonymous_requests(
    app: FastAPI, client: AsyncClient
) -> None:
    checked = 0
    for method, path in routes(app):
        if (method, path) in PUBLIC:
            continue
        r = await client.request(method, concrete(path), json={})
        assert r.status_code == 401, f"{method} {path} answered {r.status_code} without credentials"
        checked += 1
    assert checked > 30


async def test_every_unsafe_route_refuses_a_foreign_origin(
    app: FastAPI, authed: AsyncClient
) -> None:
    for method, path in routes(app):
        if method == "GET":
            continue
        r = await authed.request(
            method, concrete(path), json={}, headers={"Origin": "https://evil.example"}
        )
        assert r.status_code == 403, (
            f"{method} {path} accepted a cross-site request ({r.status_code})"
        )
        assert r.json()["error"]["code"] == "origin_rejected"


async def test_api_keys_reach_only_the_public_api(app: FastAPI, authed: AsyncClient) -> None:
    secret = (await authed.post("/api/v1/developer/keys", json={"name": "probe"})).json()["secret"]
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://testserver") as bare:
        for method, path in routes(app):
            if (method, path) in PUBLIC:
                continue
            r = await bare.request(
                method, concrete(path), json={}, headers={"Authorization": f"Bearer {secret}"}
            )
            if (method, path) in KEY_ROUTES:
                assert r.status_code != 401, f"{method} {path} should accept API keys"
            else:
                assert r.status_code == 401, (
                    f"{method} {path} accepted an API key ({r.status_code})"
                )


@pytest.mark.parametrize("cookie", ["", "garbage", "a" * 4096])
async def test_bad_session_cookies_are_rejected(client: AsyncClient, cookie: str) -> None:
    client.cookies.set("compresso_session", cookie)
    r = await client.get("/api/v1/auth/me")
    assert r.status_code == 401
