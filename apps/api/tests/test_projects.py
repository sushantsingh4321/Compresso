from __future__ import annotations

from fastapi import FastAPI
from httpx import ASGITransport, AsyncClient

from tests.conftest import ORIGIN, PASSWORD
from tests.test_history import run_body


async def test_projects_require_sign_in(client: AsyncClient) -> None:
    assert (await client.get("/api/v1/projects")).status_code == 401
    assert (await client.post("/api/v1/projects", json={"name": "x"})).status_code == 401


async def test_crud_and_unique_names(authed: AsyncClient) -> None:
    assert (await authed.get("/api/v1/projects")).json() == {"items": []}
    r = await authed.post(
        "/api/v1/projects", json={"name": "  Support   bot ", "description": "FAQ"}
    )
    assert r.status_code == 201, r.text
    p = r.json()
    assert p["name"] == "Support bot" and p["runs"] == 0

    dup = await authed.post("/api/v1/projects", json={"name": "Support bot"})
    assert dup.status_code == 409 and dup.json()["error"]["code"] == "project_exists"
    assert (await authed.post("/api/v1/projects", json={"name": "   "})).status_code == 422

    await authed.post("/api/v1/projects", json={"name": "Alpha"})
    names = [x["name"] for x in (await authed.get("/api/v1/projects")).json()["items"]]
    assert names == ["Alpha", "Support bot"]

    r = await authed.patch(f"/api/v1/projects/{p['id']}", json={"name": "Help bot"})
    assert r.status_code == 200 and r.json()["name"] == "Help bot"
    assert r.json()["description"] == "FAQ"
    clash = await authed.patch(f"/api/v1/projects/{p['id']}", json={"name": "Alpha"})
    assert clash.status_code == 409

    assert (await authed.delete(f"/api/v1/projects/{p['id']}")).status_code == 204
    assert (await authed.get(f"/api/v1/projects/{p['id']}")).status_code == 404


async def test_runs_in_projects(authed: AsyncClient) -> None:
    pid = (await authed.post("/api/v1/projects", json={"name": "P"})).json()["id"]
    saved = await authed.post("/api/v1/history", json=run_body(project_id=pid))
    assert saved.status_code == 201 and saved.json()["project_id"] == pid
    loose = (await authed.post("/api/v1/history", json=run_body())).json()
    assert loose["project_id"] is None

    listed = (await authed.get("/api/v1/history", params={"project_id": pid})).json()
    assert listed["total"] == 1
    assert (await authed.get(f"/api/v1/projects/{pid}")).json()["runs"] == 1

    r = await authed.put(f"/api/v1/history/{loose['id']}/project", json={"project_id": pid})
    assert r.status_code == 200 and r.json()["project_id"] == pid
    assert (await authed.get("/api/v1/projects")).json()["items"][0]["runs"] == 2

    r = await authed.put(f"/api/v1/history/{loose['id']}/project", json={"project_id": None})
    assert r.json()["project_id"] is None

    # Deleting the project keeps its results, ungrouped.
    await authed.delete(f"/api/v1/projects/{pid}")
    runs = (await authed.get("/api/v1/history")).json()
    assert runs["total"] == 2
    assert all(item["project_id"] is None for item in runs["items"])

    missing = "00000000-0000-0000-0000-000000000000"
    assert (
        await authed.post("/api/v1/history", json=run_body(project_id=missing))
    ).status_code == 404
    assert (await authed.get("/api/v1/history", params={"project_id": missing})).status_code == 404


async def test_projects_are_private_to_the_workspace(authed: AsyncClient, app: FastAPI) -> None:
    pid = (await authed.post("/api/v1/projects", json={"name": "Mine"})).json()["id"]
    async with AsyncClient(
        transport=ASGITransport(app=app), base_url="http://testserver", headers={"Origin": ORIGIN}
    ) as other:
        await other.post(
            "/api/v1/auth/signup", json={"email": "other@example.com", "password": PASSWORD}
        )
        assert (await other.get(f"/api/v1/projects/{pid}")).status_code == 404
        assert (await other.patch(f"/api/v1/projects/{pid}", json={"name": "x"})).status_code == 404
        assert (await other.delete(f"/api/v1/projects/{pid}")).status_code == 404
        assert (
            await other.post("/api/v1/history", json=run_body(project_id=pid))
        ).status_code == 404
        own = (await other.post("/api/v1/history", json=run_body())).json()
        r = await other.put(f"/api/v1/history/{own['id']}/project", json={"project_id": pid})
        assert r.status_code == 404
        # Same name is fine in another workspace.
        assert (await other.post("/api/v1/projects", json={"name": "Mine"})).status_code == 201
