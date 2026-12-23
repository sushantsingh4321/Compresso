from __future__ import annotations

import uuid
from collections.abc import AsyncIterator
from datetime import timedelta

import pytest
from fastapi import FastAPI
from httpx import ASGITransport, AsyncClient
from sqlalchemy import func, select, update

from app.models import ApiKey, ApiUsage
from app.models._mixins import utcnow
from tests.conftest import ORIGIN, PASSWORD

ANALYZE = {
    "text": "Hello world",
    "models": ["gpt-4o"],
    "include_tokens": False,
    "include_insights": False,
}


@pytest.fixture
async def bare(app: FastAPI) -> AsyncIterator[AsyncClient]:
    """A server-to-server caller: no cookies, no Origin header."""
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://testserver") as c:
        yield c


async def _key(authed: AsyncClient, name: str = "CI", **extra: object) -> dict:
    r = await authed.post("/api/v1/developer/keys", json={"name": name, **extra})
    assert r.status_code == 201, r.text
    return r.json()


def _auth(secret: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {secret}"}


async def test_key_management_needs_a_session(bare: AsyncClient, authed: AsyncClient) -> None:
    assert (await bare.get("/api/v1/developer/keys")).status_code == 401
    key = await _key(authed)
    # A key cannot manage keys or read account data.
    for method, path in [
        ("GET", "/api/v1/developer/keys"),
        ("POST", "/api/v1/developer/keys"),
        ("GET", "/api/v1/developer/usage"),
        ("GET", "/api/v1/history"),
        ("GET", "/api/v1/account/export"),
    ]:
        r = await bare.request(method, path, headers=_auth(key["secret"]), json={"name": "x"})
        assert r.status_code == 401, path


async def test_create_list_and_secret_shown_once(authed: AsyncClient) -> None:
    key = await _key(authed, "  Build   server ", expires_in_days=30)
    assert key["name"] == "Build server"
    assert key["secret"].startswith("cmp_") and len(key["secret"]) > 40
    assert key["secret"].startswith(key["prefix"]) and key["status"] == "active"
    assert key["expires_at"] is not None and key["last_used_at"] is None
    listed = (await authed.get("/api/v1/developer/keys")).json()
    assert listed["max_active"] == 25
    assert "secret" not in listed["items"][0]
    assert (await authed.post("/api/v1/developer/keys", json={"name": " "})).status_code == 422


async def test_key_calls_public_endpoints_and_usage_is_recorded(
    authed: AsyncClient, bare: AsyncClient
) -> None:
    key = await _key(authed)
    h = _auth(key["secret"])
    r = await bare.post("/api/v1/analyze", json=ANALYZE, headers=h)
    assert r.status_code == 200, r.text
    assert r.json()["results"][0]["token_count"] > 0
    body = {
        "text": "In order to plan, we met prior to the launch.",
        "model": "gpt-4o",
        "level": "balanced",
        "use_llm": False,
    }
    assert (await bare.post("/api/v1/optimize/text", json=body, headers=h)).status_code == 200
    assert (
        await bare.post("/api/v1/compare", json={"original": "hi", "models": ["gpt-4o"]}, headers=h)
    ).status_code == 200
    assert (
        await bare.post("/api/v1/analyze", json={"text": "x", "models": []}, headers=h)
    ).status_code == 422

    usage = (await authed.get("/api/v1/developer/usage", params={"days": 7})).json()
    assert usage["requests"] == 4 and usage["errors"] == 1 and usage["rate_limited"] == 0
    assert len(usage["by_day"]) == 7 and usage["by_day"][-1]["requests"] == 4
    endpoints = {(e["method"], e["endpoint"]): e for e in usage["by_endpoint"]}
    assert endpoints[("POST", "/api/v1/analyze")]["requests"] == 2
    assert endpoints[("POST", "/api/v1/analyze")]["errors"] == 1
    assert ("POST", "/api/v1/optimize/text") in endpoints
    [by_key] = usage["by_key"]
    assert by_key["key_id"] == key["id"] and by_key["requests"] == 4

    # Session requests are not API usage.
    await authed.post("/api/v1/analyze", json=ANALYZE)
    assert (await authed.get("/api/v1/developer/usage")).json()["requests"] == 4
    listed = (await authed.get("/api/v1/developer/keys")).json()["items"][0]
    assert listed["last_used_at"] is not None


async def test_bad_revoked_and_expired_keys(
    authed: AsyncClient, bare: AsyncClient, app: FastAPI
) -> None:
    for header in ("Bearer nope", "Bearer cmp_unknown", "Basic abc"):
        r = await bare.post("/api/v1/analyze", json=ANALYZE, headers={"Authorization": header})
        assert r.status_code == 401
        assert r.json()["error"]["code"] == "invalid_api_key"

    key = await _key(authed)
    r = await authed.post(f"/api/v1/developer/keys/{key['id']}/revoke")
    assert r.status_code == 200 and r.json()["status"] == "revoked"
    r = await bare.post("/api/v1/analyze", json=ANALYZE, headers=_auth(key["secret"]))
    assert r.status_code == 401 and r.json()["error"]["code"] == "api_key_revoked"

    old = await _key(authed, "old", expires_in_days=1)
    async with app.state.db.sessionmaker() as s:
        await s.execute(
            update(ApiKey)
            .where(ApiKey.id == uuid.UUID(old["id"]))
            .values(expires_at=utcnow() - timedelta(seconds=1))
        )
        await s.commit()
    r = await bare.post("/api/v1/analyze", json=ANALYZE, headers=_auth(old["secret"]))
    assert r.status_code == 401 and r.json()["error"]["code"] == "api_key_expired"
    statuses = {
        k["name"]: k["status"] for k in (await authed.get("/api/v1/developer/keys")).json()["items"]
    }
    assert statuses == {"CI": "revoked", "old": "expired"}


async def test_per_key_rate_limit(authed: AsyncClient, bare: AsyncClient, app: FastAPI) -> None:
    app.state.api_key_limiter.limit = 2
    key = await _key(authed)
    h = _auth(key["secret"])
    codes = [
        (await bare.post("/api/v1/analyze", json=ANALYZE, headers=h)).status_code for _ in range(3)
    ]
    assert codes == [200, 200, 429]
    usage = (await authed.get("/api/v1/developer/usage")).json()
    assert usage["requests"] == 3 and usage["rate_limited"] == 1


async def test_active_key_limit(authed: AsyncClient, app: FastAPI) -> None:
    app.state.settings.api_keys_per_workspace = 2
    a = await _key(authed, "a")
    await _key(authed, "b")
    r = await authed.post("/api/v1/developer/keys", json={"name": "c"})
    assert r.status_code == 409 and r.json()["error"]["code"] == "too_many_keys"
    await authed.post(f"/api/v1/developer/keys/{a['id']}/revoke")
    await _key(authed, "c")


async def test_keys_are_private_to_the_workspace(authed: AsyncClient, app: FastAPI) -> None:
    key = await _key(authed)
    async with AsyncClient(
        transport=ASGITransport(app=app), base_url="http://testserver", headers={"Origin": ORIGIN}
    ) as other:
        await other.post(
            "/api/v1/auth/signup", json={"email": "other@example.com", "password": PASSWORD}
        )
        assert (await other.post(f"/api/v1/developer/keys/{key['id']}/revoke")).status_code == 404
        assert (await other.get("/api/v1/developer/keys")).json()["items"] == []


async def test_usage_window_and_retention(
    authed: AsyncClient, bare: AsyncClient, app: FastAPI
) -> None:
    key = await _key(authed)
    await bare.post("/api/v1/analyze", json=ANALYZE, headers=_auth(key["secret"]))
    async with app.state.db.sessionmaker() as s:
        await s.execute(update(ApiUsage).values(created_at=utcnow() - timedelta(days=120)))
        await s.commit()
    assert (await authed.get("/api/v1/developer/usage")).json()["requests"] == 0
    async with app.state.db.sessionmaker() as s:
        assert await s.scalar(select(func.count()).select_from(ApiUsage)) == 0
    assert (await authed.get("/api/v1/developer/usage", params={"days": 91})).status_code == 422


async def test_account_deletion_removes_keys(
    authed: AsyncClient, bare: AsyncClient, app: FastAPI
) -> None:
    key = await _key(authed)
    await bare.post("/api/v1/analyze", json=ANALYZE, headers=_auth(key["secret"]))
    export = (await authed.get("/api/v1/account/export")).json()
    assert export["api_keys"][0]["prefix"] == key["prefix"] and export["api_usage_records"] == 1
    assert key["secret"] not in str(export)
    r = await authed.post(
        "/api/v1/account/delete", json={"confirm_email": "tok@example.com", "password": PASSWORD}
    )
    assert r.status_code == 204
    r = await bare.post("/api/v1/analyze", json=ANALYZE, headers=_auth(key["secret"]))
    assert r.status_code == 401
    async with app.state.db.sessionmaker() as s:
        assert await s.scalar(select(func.count()).select_from(ApiKey)) == 0
        assert await s.scalar(select(func.count()).select_from(ApiUsage)) == 0


async def test_openapi_declares_the_bearer_scheme(client: AsyncClient) -> None:
    spec = (await client.get("/api/openapi.json")).json()
    assert spec["components"]["securitySchemes"]["ApiKey"]["scheme"] == "bearer"
    assert {"ApiKey": []} in spec["paths"]["/api/v1/analyze"]["post"]["security"]
