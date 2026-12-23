from __future__ import annotations

import uuid
from collections.abc import AsyncIterator

import pytest
from fastapi import FastAPI
from httpx import ASGITransport, AsyncClient
from sqlalchemy import select, update

from app.core.config import Settings
from app.models import UsageCounter, User
from app.modules.plans import metering, plans
from app.modules.plans.plans import Metric
from scripts.set_admin import run as set_admin
from tests.conftest import ORIGIN, PASSWORD

ANALYZE = {
    "text": "Hello world",
    "models": ["gpt-4o"],
    "include_tokens": False,
    "include_insights": False,
}


async def _make_admin(app: FastAPI, email: str) -> None:
    async with app.state.db.sessionmaker() as s:
        await s.execute(update(User).where(User.email == email).values(is_admin=True))
        await s.commit()


@pytest.fixture
async def other(app: FastAPI) -> AsyncIterator[AsyncClient]:
    async with AsyncClient(
        transport=ASGITransport(app=app), base_url="http://testserver", headers={"Origin": ORIGIN}
    ) as c:
        r = await c.post(
            "/api/v1/auth/signup", json={"email": "other@example.com", "password": PASSWORD}
        )
        assert r.status_code == 201
        yield c


async def test_plan_and_metering(authed: AsyncClient) -> None:
    p = (await authed.get("/api/v1/plan")).json()
    assert p["plan"]["id"] == "free" and p["billing_configured"] is False
    assert [x["id"] for x in p["plans"]] == ["free", "pro"]  # unlimited is not listed
    meters = {m["metric"]: m for m in p["meters"]}
    assert meters["analyze"] == {
        "metric": "analyze",
        "label": "Token analyses",
        "used": 0,
        "limit": 3000,
    }

    await authed.post("/api/v1/analyze", json=ANALYZE)
    await authed.post("/api/v1/analyze", json=ANALYZE)
    body = {
        "text": "In order to plan, we met.",
        "model": "gpt-4o",
        "level": "balanced",
        "use_llm": False,
    }
    await authed.post("/api/v1/optimize/text", json=body)
    await authed.post("/api/v1/verify", json={"original": "a", "optimized": "a"})
    await authed.post("/api/v1/compare", json={"original": "hi", "models": ["gpt-4o"]})
    await authed.post(
        "/api/v1/documents/extract", files={"file": ("a.txt", b"hello", "text/plain")}
    )
    meters = {m["metric"]: m["used"] for m in (await authed.get("/api/v1/plan")).json()["meters"]}
    assert meters == {
        "analyze": 2,
        "optimize": 1,
        "verify": 1,
        "compare": 1,
        "claude": 0,  # use_llm was off, and no Claude credentials are configured
        "document": 1,
        "api_request": 0,
    }
    assert (await authed.get("/api/v1/auth/me")).json()["workspace"]["plan"] == "free"


async def test_quota_is_enforced(authed: AsyncClient, monkeypatch: pytest.MonkeyPatch) -> None:
    free = plans.PLANS["free"]
    monkeypatch.setitem(free.limits, Metric.ANALYZE, 2)
    assert (await authed.post("/api/v1/analyze", json=ANALYZE)).status_code == 200
    assert (await authed.post("/api/v1/analyze", json=ANALYZE)).status_code == 200
    r = await authed.post("/api/v1/analyze", json=ANALYZE)
    assert r.status_code == 429
    err = r.json()["error"]
    assert err["code"] == "quota_exceeded" and err["details"]["limit"] == 2
    assert "resets on 1 " in err["message"]
    # Other metrics are unaffected.
    assert (
        await authed.post("/api/v1/compare", json={"original": "hi", "models": ["gpt-4o"]})
    ).status_code == 200


async def test_api_requests_are_metered_per_workspace(
    authed: AsyncClient, app: FastAPI, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setitem(plans.PLANS["free"].limits, Metric.API_REQUEST, 1)
    secret = (await authed.post("/api/v1/developer/keys", json={"name": "k"})).json()["secret"]
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://testserver") as bare:
        h = {"Authorization": f"Bearer {secret}"}
        assert (await bare.post("/api/v1/analyze", json=ANALYZE, headers=h)).status_code == 200
        r = await bare.post("/api/v1/analyze", json=ANALYZE, headers=h)
        assert r.status_code == 429 and r.json()["error"]["code"] == "quota_exceeded"
    meters = {m["metric"]: m["used"] for m in (await authed.get("/api/v1/plan")).json()["meters"]}
    assert meters["api_request"] == 1 and meters["analyze"] == 1


async def test_consume_is_atomic_at_the_limit(
    app: FastAPI, authed: AsyncClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setitem(plans.PLANS["free"].limits, Metric.OPTIMIZE, 3)
    ws_id = uuid.UUID((await authed.get("/api/v1/auth/me")).json()["workspace"]["id"])
    from app.models import Workspace

    ok = failed = 0
    for _ in range(5):
        async with app.state.db.sessionmaker() as s:
            ws = await s.get(Workspace, ws_id)
            assert ws is not None
            try:
                await metering.consume(s, ws, Metric.OPTIMIZE)
                ok += 1
            except metering.QuotaExceeded:
                failed += 1
    assert (ok, failed) == (3, 2)
    async with app.state.db.sessionmaker() as s:
        counter = await s.scalar(select(UsageCounter).where(UsageCounter.metric == "optimize"))
        assert counter is not None and counter.count == 3


def test_period_helpers() -> None:
    from datetime import UTC, datetime

    assert metering.period_of(datetime(2026, 12, 31, 23, 59, tzinfo=UTC)) == "2026-12"
    assert metering.next_reset(datetime(2026, 12, 31, tzinfo=UTC)) == datetime(
        2027, 1, 1, tzinfo=UTC
    )
    assert metering.next_reset(datetime(2026, 3, 15, tzinfo=UTC)) == datetime(
        2026, 4, 1, tzinfo=UTC
    )


async def test_admin_routes_need_an_admin(authed: AsyncClient, client: AsyncClient) -> None:
    for path in ("/api/v1/admin/overview", "/api/v1/admin/users", "/api/v1/admin/audit"):
        r = await authed.get(path)
        assert r.status_code == 403 and r.json()["error"]["code"] == "not_admin"
    assert (await authed.get("/api/v1/auth/me")).json()["user"]["is_admin"] is False


async def test_admin_overview_users_and_changes(
    authed: AsyncClient, other: AsyncClient, app: FastAPI
) -> None:
    await _make_admin(app, "tok@example.com")
    await other.post("/api/v1/analyze", json=ANALYZE)
    await other.post(
        "/api/v1/history",
        json={
            "original": "In order to plan, we met.",
            "optimized": "To plan, we met.",
            "mode": "text",
            "level": "balanced",
            "model": "gpt-4o",
            "source": "rules",
            "edits_total": 1,
            "edits_accepted": 1,
        },
    )

    o = (await authed.get("/api/v1/admin/overview")).json()
    assert o["users"] == 2 and o["admins"] == 1 and o["active_users"] == 2
    assert o["workspaces_by_plan"] == {"free": 2}
    assert o["saved_results"] == 1 and o["usage_this_period"]["analyze"] == 1

    users = (await authed.get("/api/v1/admin/users", params={"query": "OTHER"})).json()
    assert users["total"] == 1
    [u] = users["items"]
    assert (
        u["email"] == "other@example.com"
        and u["saved_results"] == 1
        and u["usage_this_period"] == 1
    )
    assert "original_text" not in str(users)

    r = await authed.patch(f"/api/v1/admin/users/{u['id']}", json={"plan": "pro"})
    assert r.status_code == 200 and r.json()["plan"] == "pro"
    assert (await other.get("/api/v1/plan")).json()["plan"]["id"] == "pro"
    assert (
        await authed.patch(f"/api/v1/admin/users/{u['id']}", json={"plan": "gold"})
    ).status_code == 422

    r = await authed.patch(f"/api/v1/admin/users/{u['id']}", json={"status": "suspended"})
    assert r.json()["status"] == "suspended"
    assert (await other.get("/api/v1/auth/me")).status_code == 401  # sessions revoked
    r = await other.post(
        "/api/v1/auth/login", json={"email": "other@example.com", "password": PASSWORD}
    )
    assert r.status_code == 401 and r.json()["error"]["code"] == "account_inactive"

    me = (await authed.get("/api/v1/auth/me")).json()["user"]
    r = await authed.patch(f"/api/v1/admin/users/{me['id']}", json={"status": "suspended"})
    assert r.status_code == 409 and r.json()["error"]["code"] == "cannot_change_self"

    await authed.patch(f"/api/v1/admin/users/{u['id']}", json={"status": "active"})
    r = await other.post(
        "/api/v1/auth/login", json={"email": "other@example.com", "password": PASSWORD}
    )
    assert r.status_code == 200

    events = (await authed.get("/api/v1/admin/audit")).json()
    assert events["total"] == 3
    actions = [(e["action"], e["details"]) for e in events["items"]]
    assert ("workspace.plan", {"from": "free", "to": "pro"}) in actions
    assert ("user.status", {"from": "active", "to": "suspended"}) in actions
    assert all(e["actor_email"] == "tok@example.com" for e in events["items"])
    assert (
        await authed.patch(f"/api/v1/admin/users/{uuid.uuid4()}", json={"plan": "pro"})
    ).status_code == 404


async def test_api_keys_cannot_use_admin_routes(authed: AsyncClient, app: FastAPI) -> None:
    await _make_admin(app, "tok@example.com")
    secret = (await authed.post("/api/v1/developer/keys", json={"name": "k"})).json()["secret"]
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://testserver") as bare:
        r = await bare.get("/api/v1/admin/overview", headers={"Authorization": f"Bearer {secret}"})
        assert r.status_code == 401


async def test_set_admin_script(authed: AsyncClient, settings: Settings, app: FastAPI) -> None:
    assert await set_admin("TOK@example.com", False, settings) == 0
    assert (await authed.get("/api/v1/auth/me")).json()["user"]["is_admin"] is True
    events = (await authed.get("/api/v1/admin/audit")).json()["items"]
    assert events[0]["action"] == "user.admin" and events[0]["actor_email"] is None
    assert await set_admin("nobody@example.com", False, settings) == 1
    assert await set_admin("tok@example.com", True, settings) == 0
    assert (await authed.get("/api/v1/auth/me")).json()["user"]["is_admin"] is False
