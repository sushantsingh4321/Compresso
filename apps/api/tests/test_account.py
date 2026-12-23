from __future__ import annotations

import uuid
from datetime import timedelta

from fastapi import FastAPI
from httpx import AsyncClient
from sqlalchemy import func, select, update

from app.models import OptimizationRun, Project, User, UserSession, Workspace
from app.models._mixins import utcnow
from tests.conftest import PASSWORD
from tests.test_history import run_body


async def _count(app: FastAPI, model: type) -> int:
    async with app.state.db.sessionmaker() as s:
        return int(await s.scalar(select(func.count()).select_from(model)) or 0)


async def test_account_requires_sign_in(client: AsyncClient) -> None:
    assert (await client.get("/api/v1/account/privacy")).status_code == 401
    assert (await client.get("/api/v1/account/export")).status_code == 401
    r = await client.post("/api/v1/account/delete", json={"confirm_email": "x"})
    assert r.status_code == 401


async def test_retention_deletes_old_results(authed: AsyncClient, app: FastAPI) -> None:
    p = (await authed.get("/api/v1/account/privacy")).json()
    assert p == {
        "history_retention_days": None,
        "saved_runs": 0,
        "projects": 0,
        "has_password": True,
    }

    old = (await authed.post("/api/v1/history", json=run_body())).json()
    await authed.post("/api/v1/history", json=run_body())
    async with app.state.db.sessionmaker() as s:
        await s.execute(
            update(OptimizationRun)
            .where(OptimizationRun.id == uuid.UUID(old["id"]))
            .values(created_at=utcnow() - timedelta(days=40))
        )
        await s.commit()
    assert (await authed.get("/api/v1/history")).json()["total"] == 2  # kept by default

    assert (
        await authed.put("/api/v1/account/privacy", json={"history_retention_days": 0})
    ).status_code == 422
    r = await authed.put("/api/v1/account/privacy", json={"history_retention_days": 30})
    assert r.status_code == 200
    assert r.json()["history_retention_days"] == 30 and r.json()["saved_runs"] == 1
    assert (await authed.get(f"/api/v1/history/{old['id']}")).status_code == 404

    r = await authed.put("/api/v1/account/privacy", json={"history_retention_days": None})
    assert r.json()["history_retention_days"] is None


async def test_export_contains_everything_but_secrets(authed: AsyncClient) -> None:
    pid = (await authed.post("/api/v1/projects", json={"name": "P"})).json()["id"]
    await authed.post("/api/v1/history", json=run_body(project_id=pid))
    r = await authed.get("/api/v1/account/export")
    assert r.status_code == 200
    assert r.headers["content-disposition"].startswith('attachment; filename="compresso-export-')
    assert r.headers["cache-control"] == "no-store"
    data = r.json()
    assert data["format"] == "compresso-export/1"
    assert data["user"]["email"] == "tok@example.com"
    assert data["projects"][0]["name"] == "P"
    [run] = data["saved_results"]
    assert run["project_id"] == pid and run["original_text"] == run_body()["original"]
    assert len(data["sessions"]) == 1
    text = r.text
    assert "argon2" not in text and "token_hash" not in text and "password_hash" not in text


async def test_delete_account(authed: AsyncClient, app: FastAPI) -> None:
    pid = (await authed.post("/api/v1/projects", json={"name": "P"})).json()["id"]
    await authed.post("/api/v1/history", json=run_body(project_id=pid))

    r = await authed.post(
        "/api/v1/account/delete", json={"confirm_email": "nope@example.com", "password": PASSWORD}
    )
    assert r.status_code == 422 and r.json()["error"]["code"] == "confirmation_mismatch"
    r = await authed.post(
        "/api/v1/account/delete", json={"confirm_email": "tok@example.com", "password": "wrong"}
    )
    assert r.status_code == 401
    r = await authed.post("/api/v1/account/delete", json={"confirm_email": "tok@example.com"})
    assert r.status_code == 401
    assert (await authed.get("/api/v1/auth/me")).status_code == 200

    r = await authed.post(
        "/api/v1/account/delete", json={"confirm_email": " TOK@example.com", "password": PASSWORD}
    )
    assert r.status_code == 204
    assert "compresso_session" in r.headers.get("set-cookie", "")
    for model in (User, Workspace, Project, OptimizationRun, UserSession):
        assert await _count(app, model) == 0, model
    assert (await authed.get("/api/v1/auth/me")).status_code == 401
    r = await authed.post(
        "/api/v1/auth/login", json={"email": "tok@example.com", "password": PASSWORD}
    )
    assert r.status_code == 401
    # The address is free again.
    r = await authed.post(
        "/api/v1/auth/signup", json={"email": "tok@example.com", "password": PASSWORD}
    )
    assert r.status_code == 201
