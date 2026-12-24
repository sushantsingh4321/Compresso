"""Phase 9: public plans and support info, error tracking and the health view."""

from __future__ import annotations

import json

import pytest
from fastapi import APIRouter, FastAPI
from httpx import ASGITransport, AsyncClient
from sqlalchemy import select, update

from app.core.monitoring import RequestStats
from app.models import ErrorEvent, User
from tests.conftest import ORIGIN, PASSWORD


async def _make_admin(app: FastAPI, email: str = "tok@example.com") -> None:
    async with app.state.db.sessionmaker() as s:
        await s.execute(update(User).where(User.email == email).values(is_admin=True))
        await s.commit()


async def test_public_plans_and_support(client: AsyncClient, app: FastAPI) -> None:
    body = (await client.get("/api/v1/plans")).json()
    assert body["billing_configured"] is False and body["signup_mode"] == "open"
    ids = [p["id"] for p in body["plans"]]
    assert "free" in ids
    assert all("price" not in json.dumps(p).lower() for p in body["plans"])
    assert (await client.get("/api/v1/support")).json() == {"email": None}
    app.state.settings.support_email = "help@example.com"
    assert (await client.get("/api/v1/support")).json() == {"email": "help@example.com"}


@pytest.fixture
def broken_route(app: FastAPI) -> None:
    router = APIRouter()

    @router.get("/api/v1/boom/{item_id}")
    async def boom(item_id: str) -> None:
        raise ValueError(f"secret user text {item_id}")

    app.include_router(router)


async def test_unhandled_errors_are_recorded_without_their_message(
    app: FastAPI, authed: AsyncClient, broken_route: None
) -> None:
    async with AsyncClient(
        transport=ASGITransport(app=app, raise_app_exceptions=False),
        base_url="http://testserver",
        headers={"Origin": ORIGIN},
        cookies=authed.cookies,
    ) as c:
        for i in ("1", "2"):
            r = await c.get(f"/api/v1/boom/{i}")
            assert r.status_code == 500 and r.json()["error"]["code"] == "internal_error"
    async with app.state.db.sessionmaker() as s:
        events = list(await s.scalars(select(ErrorEvent)))
    assert len(events) == 2 and len({e.fingerprint for e in events}) == 1
    e = events[0]
    assert e.source == "api" and e.kind == "ValueError" and e.status == 500
    assert e.route == "/api/v1/boom/{item_id}"
    assert "secret user text" not in e.message and "tests/test_launch.py" not in e.message
    assert e.request_id and e.user_id is not None

    await _make_admin(app)
    out = (await authed.get("/api/v1/admin/errors")).json()
    assert out["events"] == 2 and out["external_tracking"] == "not_configured"
    [group] = out["groups"]
    assert group["events"] == 2 and group["users"] == 1 and group["kind"] == "ValueError"


async def test_browser_error_reports(app: FastAPI, client: AsyncClient) -> None:
    body = {
        "kind": "render",
        "message": "TypeError: x is undefined\n    at Page (page.js:1:2)",
        "page": "/workspace/history?id=1#top",
        "digest": "abc123",
        "release": "web-1",
    }
    assert (await client.post("/api/v1/client-errors", json=body)).status_code == 204
    async with app.state.db.sessionmaker() as s:
        e = (await s.scalars(select(ErrorEvent))).one()
    assert e.source == "web" and e.message == "TypeError: x is undefined"
    assert e.route == "/workspace/history" and e.request_id == "abc123" and e.user_id is None

    for _ in range(25):
        r = await client.post("/api/v1/client-errors", json=body)
    assert r.status_code == 429
    bad = {**body, "kind": "anything"}
    assert (await client.post("/api/v1/client-errors", json=bad)).status_code == 422


async def test_health_view(app: FastAPI, authed: AsyncClient) -> None:
    assert (await authed.get("/api/v1/admin/health")).status_code == 403
    await _make_admin(app)
    await authed.get("/api/v1/history/00000000-0000-0000-0000-000000000000")
    h = (await authed.get("/api/v1/admin/health")).json()
    assert h["scope"] == "this_process" and h["window_minutes"] == 15
    routes = {r["route"]: r for r in h["routes"]}
    assert routes["GET /api/v1/history/{run_id}"]["client_errors"] == 1
    assert h["total"]["requests"] >= 3
    checks = {c["name"]: c["status"] for c in h["checks"]}
    assert checks["database"] == "ok" and checks["redis"] == "not_configured"
    assert checks["error_tracking"] == "not_configured"


def test_request_stats_window() -> None:
    now = [1_000_000.0]
    stats = RequestStats(clock=lambda: now[0])
    stats.record("GET", "/a", 200, 10)
    stats.record("GET", "/a", 503, 30)
    total, routes = stats.snapshot()
    assert total.requests == 2 and total.server_errors == 1 and routes[0].p50_ms == 20
    now[0] += 16 * 60
    total, routes = stats.snapshot()
    assert total.requests == 0 and routes == []


async def test_deleting_an_account_keeps_errors_without_the_user(
    app: FastAPI, authed: AsyncClient
) -> None:
    await authed.post(
        "/api/v1/client-errors", json={"kind": "error", "message": "boom", "page": "/workspace"}
    )
    export = (await authed.get("/api/v1/account/export")).json()
    assert export["errors"][0]["message"] == "boom"
    r = await authed.post(
        "/api/v1/account/delete", json={"confirm_email": "tok@example.com", "password": PASSWORD}
    )
    assert r.status_code == 204
    async with app.state.db.sessionmaker() as s:
        e = (await s.scalars(select(ErrorEvent))).one()
    assert e.user_id is None
