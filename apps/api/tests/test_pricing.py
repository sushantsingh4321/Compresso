from __future__ import annotations

from datetime import date
from decimal import Decimal

from httpx import AsyncClient

from app.modules.pricing.prices import PRICES
from app.modules.tokenization.registry import MODELS


def test_every_price_belongs_to_a_supported_model_and_cites_its_source() -> None:
    assert set(PRICES) <= set(MODELS)
    for price in PRICES.values():
        assert price.source.startswith("https://")
        assert price.checked_on == date(2026, 12, 23)
        assert price.input_per_mtok > 0 and price.output_per_mtok > price.input_per_mtok


def test_prompt_length_tiers() -> None:
    haiku = PRICES["claude-haiku-5-5"]
    assert haiku.input_cost(100_000) == Decimal("0.01")
    assert haiku.input_cost(100_001) == Decimal("0.50") * 100_001 / 1_000_000
    pro = PRICES["gemini-3.1-pro-preview"]
    assert pro.input_rate(200_000) == Decimal("2.00")
    assert pro.input_rate(200_001) == Decimal("4.00")


async def test_pricing_endpoint_states_missing_prices(client: AsyncClient) -> None:
    r = await client.get("/api/v1/pricing")
    assert r.status_code == 200
    rows = {m["model_id"]: m for m in r.json()["models"]}
    assert rows["gpt-4o"]["price"]["input_per_mtok"] == 2.5
    assert rows["gpt-4o"]["no_price_reason"] is None
    assert rows["gpt-5"]["price"] is None
    assert "OpenAI" in rows["gpt-5"]["no_price_reason"]
    assert rows["llama-3.3"]["price"] is None
    assert "Open-weight" in rows["llama-3.3"]["no_price_reason"]
    assert rows["claude-haiku-5-5"]["price"]["tier_above_tokens"] == 100_000


async def test_compare_counts_each_model_with_its_tokenizer(authed: AsyncClient) -> None:
    original = "In order to plan, we met prior to the launch."
    optimized = "To plan, we met before the launch."
    r = await authed.post(
        "/api/v1/compare",
        json={
            "original": original,
            "optimized": optimized,
            "models": ["gpt-4o", "gpt-4.1", "gpt-4", "gemini-2.5-flash-lite", "claude-opus-5-5"],
        },
    )
    assert r.status_code == 200, r.text
    rows = {row["model_id"]: row for row in r.json()["rows"]}

    async def count(model: str, text: str) -> int:
        a = await authed.post(
            "/api/v1/analyze",
            json={
                "text": text,
                "models": [model],
                "include_tokens": False,
                "include_insights": False,
            },
        )
        value: int = a.json()["results"][0]["token_count"]
        return value

    for model in ["gpt-4o", "gpt-4", "gemini-2.5-flash-lite"]:
        assert rows[model]["original_tokens"] == await count(model, original)
        assert rows[model]["optimized_tokens"] == await count(model, optimized)
    # Same tokenizer, same counts; different prices, different costs.
    assert rows["gpt-4o"]["original_tokens"] == rows["gpt-4.1"]["original_tokens"]
    t = rows["gpt-4o"]["original_tokens"]
    assert rows["gpt-4o"]["original_input_cost"] == float(Decimal("2.50") * t / 1_000_000)
    assert rows["gpt-4.1"]["original_input_cost"] == float(Decimal("2.00") * t / 1_000_000)
    # No published price: counted, but no cost.
    assert rows["gpt-4"]["original_tokens"] is not None
    assert rows["gpt-4"]["original_input_cost"] is None
    assert rows["gpt-4"]["no_price_reason"]
    # Provider-counted model without credentials: unavailable, never estimated.
    assert rows["claude-opus-5-5"]["status"] == "unavailable"
    assert rows["claude-opus-5-5"]["original_tokens"] is None
    assert rows["claude-opus-5-5"]["original_input_cost"] is None


async def test_compare_validation(authed: AsyncClient, client: AsyncClient) -> None:
    r = await authed.post("/api/v1/compare", json={"original": "hi", "models": ["nope"]})
    assert r.status_code == 422
    r = await authed.post(
        "/api/v1/compare", json={"original": "hi", "models": ["gpt-4o", "gpt-4o"]}
    )
    assert r.status_code == 422
