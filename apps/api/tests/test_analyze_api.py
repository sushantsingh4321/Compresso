from __future__ import annotations

from typing import Any

import pytest
from fastapi import FastAPI
from httpx import AsyncClient

from app.modules.tokenization.adapters import AnthropicCountAdapter


async def test_models_lists_every_provider_with_availability(client: AsyncClient) -> None:
    r = await client.get("/api/v1/models")
    assert r.status_code == 200
    body = r.json()
    providers = {m["provider"] for m in body["models"]}
    assert providers == {"openai", "anthropic", "google", "meta"}
    claude = next(m for m in body["models"] if m["id"] == "claude-opus-5-5")
    assert claude["availability"] == "needs_credentials"
    assert claude["count_kind"] == "provider_reported"
    gpt = next(m for m in body["models"] if m["id"] == "gpt-4o")
    assert gpt["availability"] == "available"
    assert gpt["count_kind"] == "exact_local"


async def test_analyze_requires_authentication(client: AsyncClient) -> None:
    r = await client.post("/api/v1/analyze", json={"text": "hi", "models": ["gpt-4o"]})
    assert r.status_code == 401


async def test_analyze_returns_tokens_words_and_insights(authed: AsyncClient) -> None:
    text = "Utilize the aforementioned resources. Utilize the aforementioned resources."
    r = await authed.post("/api/v1/analyze", json={"text": text, "models": ["gpt-4o", "gpt-4"]})
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["stats"]["words"] == 8
    first, second = body["results"]
    assert first["status"] == "ok" and first["count_kind"] == "exact_local"
    assert first["token_count"] == len(first["tokens"])
    assert first["tokens"][0]["start"] == 0 and first["tokens"][-1]["end"] == len(text)
    assert len(first["words"]) == 8
    assert second["tokenizer_id"] == "openai/cl100k_base"
    insights = body["insights"]
    assert insights["model_id"] == "gpt-4o"
    assert insights["repeated_phrases"][0]["occurrences"] == 2


async def test_unavailable_model_does_not_fail_others(authed: AsyncClient) -> None:
    r = await authed.post(
        "/api/v1/analyze", json={"text": "hello", "models": ["gpt-4o", "claude-opus-5-5"]}
    )
    assert r.status_code == 200
    ok, claude = r.json()["results"]
    assert ok["status"] == "ok"
    assert claude["status"] == "unavailable"
    assert claude["error"]["code"] == "provider_not_configured"
    assert claude["token_count"] is None


async def test_unknown_model_and_duplicates_rejected(authed: AsyncClient) -> None:
    r = await authed.post("/api/v1/analyze", json={"text": "x", "models": ["gpt-99"]})
    assert r.status_code == 422 and r.json()["error"]["code"] == "unknown_model"
    r = await authed.post("/api/v1/analyze", json={"text": "x", "models": ["gpt-4o", "gpt-4o"]})
    assert r.status_code == 422


async def test_text_limit(authed: AsyncClient, app: FastAPI) -> None:
    limit = app.state.settings.analyze_max_chars
    r = await authed.post("/api/v1/analyze", json={"text": "a" * (limit + 1), "models": ["gpt-4o"]})
    assert r.status_code == 413
    assert r.json()["error"]["code"] == "payload_too_large"


async def test_claude_counts_come_from_the_provider(
    authed: AsyncClient, app: FastAPI, monkeypatch: pytest.MonkeyPatch
) -> None:
    calls: list[dict[str, Any]] = []

    class FakeMessages:
        async def count_tokens(self, **kwargs: Any) -> Any:
            calls.append(kwargs)
            return type("R", (), {"input_tokens": 17})()

    adapter = AnthropicCountAdapter("anthropic/count-tokens", "claude-opus-5-5", api_key="test")
    adapter._client = type("C", (), {"messages": FakeMessages()})()  # type: ignore[assignment]
    app.state.tokenizers._adapters["claude-opus-5-5"] = adapter

    r = await authed.post("/api/v1/analyze", json={"text": "hello", "models": ["claude-opus-5-5"]})
    result = r.json()["results"][0]
    assert result["status"] == "ok"
    assert result["count_kind"] == "provider_reported"
    assert result["token_count"] == 17
    assert result["tokens"] is None and result["boundaries_available"] is False
    assert calls == [
        {"model": "claude-opus-5-5", "messages": [{"role": "user", "content": "hello"}]}
    ]
    assert r.json()["insights"] is None


async def test_offsets_are_utf16_code_units(authed: AsyncClient) -> None:
    # 👍 is one code point but two UTF-16 code units.
    text = "👍 ok"
    r = await authed.post("/api/v1/analyze", json={"text": text, "models": ["gpt-4o"]})
    body = r.json()
    assert body["offset_encoding"] == "utf-16"
    tokens = body["results"][0]["tokens"]
    assert tokens[-1]["end"] == len(text.encode("utf-16-le")) // 2 == 5
    ok_word = body["results"][0]["words"][-1]
    assert (ok_word["start"], ok_word["end"]) == (3, 5)
