from __future__ import annotations

from fastapi import FastAPI
from httpx import ASGITransport, AsyncClient

from tests.conftest import ORIGIN, PASSWORD

ORIGINAL = "In order to plan, we met prior to the launch. We cannot wait."
OPTIMIZED = "To plan, we met before the launch. We cannot wait."


def run_body(**overrides: object) -> dict[str, object]:
    body: dict[str, object] = {
        "original": ORIGINAL,
        "optimized": OPTIMIZED,
        "mode": "text",
        "level": "balanced",
        "model": "gpt-4o",
        "source": "rules",
        "edits_total": 2,
        "edits_accepted": 2,
    }
    body.update(overrides)
    return body


async def test_history_requires_sign_in(client: AsyncClient) -> None:
    assert (await client.get("/api/v1/history")).status_code == 401
    assert (await client.post("/api/v1/history", json=run_body())).status_code == 401


async def test_save_recounts_on_the_server(authed: AsyncClient) -> None:
    r = await authed.post("/api/v1/history", json=run_body())
    assert r.status_code == 201, r.text
    run = r.json()
    a = await authed.post(
        "/api/v1/analyze",
        json={
            "text": ORIGINAL,
            "models": ["gpt-4o"],
            "include_tokens": False,
            "include_insights": False,
        },
    )
    assert run["original_tokens"] == a.json()["results"][0]["token_count"]
    assert run["optimized_tokens"] < run["original_tokens"]
    assert run["verdict"] == "passed"
    assert run["count_kind"] == "exact_local"
    assert run["title"] == ORIGINAL
    expected = (run["original_tokens"] - run["optimized_tokens"]) * 2.5 / 1_000_000
    assert abs(run["input_cost_saved"] - expected) < 1e-12


async def test_save_records_failed_checks(authed: AsyncClient) -> None:
    r = await authed.post("/api/v1/history", json=run_body(optimized="We met. We can wait."))
    assert r.json()["verdict"] == "failed"


async def test_list_detail_delete(authed: AsyncClient) -> None:
    ids = []
    for i in range(3):
        r = await authed.post("/api/v1/history", json=run_body(original=f"{i} {ORIGINAL}"))
        ids.append(r.json()["id"])
    listing = (await authed.get("/api/v1/history", params={"limit": 2})).json()
    assert listing["total"] == 3
    assert [i["id"] for i in listing["items"]] == [ids[2], ids[1]]
    assert "original_text" not in listing["items"][0]

    detail = (await authed.get(f"/api/v1/history/{ids[0]}")).json()
    assert detail["original_text"] == f"0 {ORIGINAL}"
    assert detail["optimized_text"] == OPTIMIZED

    assert (await authed.delete(f"/api/v1/history/{ids[0]}")).status_code == 204
    assert (await authed.get(f"/api/v1/history/{ids[0]}")).status_code == 404
    assert (await authed.delete("/api/v1/history")).status_code == 204
    assert (await authed.get("/api/v1/history")).json()["total"] == 0


async def test_runs_are_private_to_their_workspace(app: FastAPI, authed: AsyncClient) -> None:
    run_id = (await authed.post("/api/v1/history", json=run_body())).json()["id"]
    async with AsyncClient(
        transport=ASGITransport(app=app), base_url="http://testserver", headers={"Origin": ORIGIN}
    ) as other:
        r = await other.post(
            "/api/v1/auth/signup", json={"email": "other@example.com", "password": PASSWORD}
        )
        assert r.status_code == 201
        assert (await other.get(f"/api/v1/history/{run_id}")).status_code == 404
        assert (await other.delete(f"/api/v1/history/{run_id}")).status_code == 404
        assert (await other.get("/api/v1/history")).json()["total"] == 0
        await other.delete("/api/v1/history")
    assert (await authed.get(f"/api/v1/history/{run_id}")).status_code == 200


async def test_summary_keeps_tokenizers_apart(authed: AsyncClient) -> None:
    empty = (await authed.get("/api/v1/history/summary")).json()
    assert empty["runs"] == 0 and empty["average_reduction_pct"] is None

    await authed.post("/api/v1/history", json=run_body())
    await authed.post("/api/v1/history", json=run_body())
    await authed.post("/api/v1/history", json=run_body(model="gpt-4"))  # no listed price
    await authed.post("/api/v1/history", json=run_body(model="claude-opus-5-5"))  # no counts
    s = (await authed.get("/api/v1/history/summary")).json()
    assert s["runs"] == 4
    assert s["measured_runs"] == 3
    assert s["runs_without_price"] == 2
    by = {m["model_id"]: m for m in s["by_model"]}
    assert by["gpt-4o"]["runs"] == 2
    assert by["gpt-4o"]["tokenizer_id"] == "openai/o200k_base"
    assert by["gpt-4"]["tokenizer_id"] == "openai/cl100k_base"
    assert by["gpt-4"]["input_cost_saved"] is None
    assert by["claude-opus-5-5"]["tokens_saved"] == 0
    assert s["input_cost_saved"] == by["gpt-4o"]["input_cost_saved"]
    assert 0 < s["average_reduction_pct"] < 100


async def test_history_validation(authed: AsyncClient) -> None:
    assert (await authed.post("/api/v1/history", json=run_body(model="nope"))).status_code == 422
    assert (await authed.post("/api/v1/history", json=run_body(source="magic"))).status_code == 422
    assert (await authed.get("/api/v1/history/not-a-uuid")).status_code == 422
