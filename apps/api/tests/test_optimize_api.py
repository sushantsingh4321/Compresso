from __future__ import annotations

from dataclasses import dataclass, field

import pytest
from fastapi import FastAPI
from httpx import AsyncClient

from app.modules.optimization.llm import LLMError, ReviewIssue, ReviewOut
from app.modules.optimization.protect import Mode
from app.modules.optimization.rules import Level

TEXT = (
    "In order to finish the report, we are in the process of reviewing a large number of "
    "files. Due to the fact that the deadline is 5 March 2026, it is important to note that "
    "we cannot wait."
)


def utf16_slice(text: str, start: int, end: int) -> str:
    return text.encode("utf-16-le")[start * 2 : end * 2].decode("utf-16-le")


async def count(client: AsyncClient, text: str, model: str = "gpt-4o") -> int:
    r = await client.post(
        "/api/v1/analyze",
        json={"text": text, "models": [model], "include_tokens": False, "include_insights": False},
    )
    assert r.status_code == 200, r.text
    value = r.json()["results"][0]["token_count"]
    assert isinstance(value, int)
    return value


@dataclass
class Fake:
    """Stands in for Claude: returns fixed text and records which calls were made."""

    rewritten: str
    verdict: ReviewOut = field(default_factory=lambda: ReviewOut(equivalent=True, issues=[]))
    fail: LLMError | None = None
    model: str = "claude-opus-5-5"
    calls: list[str] = field(default_factory=list)

    async def rewrite(self, text: str, mode: Mode, level: Level, keep: list[str]) -> str:
        self.calls.append("rewrite")
        if self.fail:
            raise self.fail
        return self.rewritten

    async def review(self, original: str, rewritten: str, mode: Mode) -> ReviewOut:
        self.calls.append("review")
        return self.verdict


async def test_requires_sign_in(client: AsyncClient) -> None:
    r = await client.post("/api/v1/optimize/text", json={"text": TEXT, "model": "gpt-4o"})
    assert r.status_code == 401


async def test_capabilities_without_credentials(client: AsyncClient, authed: AsyncClient) -> None:
    assert (await client.get("/api/v1/optimize/capabilities")).json()["llm"]["key"] == "none"
    r = await authed.get("/api/v1/optimize/capabilities")
    assert r.status_code == 200
    body = r.json()
    assert body["llm"]["available"] is False
    assert body["llm"]["key"] == "none"
    assert [lv["id"] for lv in body["levels"]] == ["conservative", "balanced", "aggressive"]
    counts = [lv["rules"] for lv in body["levels"]]
    assert counts == sorted(counts) and counts[0] > 0


@pytest.mark.parametrize("model", ["gpt-4o", "gpt-4", "gemini-2.5-flash", "gemini-3.5-flash"])
async def test_optimize_text_measures_real_savings(authed: AsyncClient, model: str) -> None:
    r = await authed.post("/api/v1/optimize/text", json={"text": TEXT, "model": model})
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["measurement"]["status"] == "ok"
    assert body["count_kind"] == "exact_local"
    assert body["llm"]["status"] == "not_requested"
    candidate = body["candidates"][body["selected"]]
    assert candidate["source"] == "rules"
    assert candidate["edits"]
    # Every kept edit saves tokens with this tokenizer.
    assert all(e["tokens_saved"] > 0 for e in candidate["edits"])
    # The counts are the tokenizer's exact counts of the two texts.
    assert body["original_tokens"] == await count(authed, TEXT, model)
    assert candidate["token_count"] == await count(authed, candidate["text"], model)
    assert candidate["token_count"] < body["original_tokens"]
    assert candidate["verification"]["verdict"] == "passed"
    assert "5 March 2026" in candidate["text"] and "cannot" in candidate["text"]


async def test_edit_offsets_are_utf16(authed: AsyncClient) -> None:
    text = "👋🏽 Hi! " + TEXT
    r = await authed.post("/api/v1/optimize/text", json={"text": text, "model": "gpt-4o"})
    edits = r.json()["candidates"][0]["edits"]
    assert edits
    for e in edits:
        assert utf16_slice(text, e["start"], e["end"]) == e["original"]


async def test_prompt_mode_keeps_structure(authed: AsyncClient) -> None:
    prompt = (
        "I would like you to summarize {document} in order to help the reader.\n"
        '```json\n{"in order to": 1}\n```\n'
        "Please reply in JSON."
    )
    r = await authed.post("/api/v1/optimize/prompt", json={"text": prompt, "model": "gpt-4o"})
    body = r.json()
    assert body["mode"] == "prompt"
    out = body["candidates"][0]["text"]
    assert out == (
        'Summarize {document} to help the reader.\n```json\n{"in order to": 1}\n```\nReply in JSON.'
    )


async def test_conservative_does_fewer_edits(authed: AsyncClient) -> None:
    async def n(level: str) -> int:
        r = await authed.post(
            "/api/v1/optimize/text", json={"text": TEXT, "model": "gpt-4o", "level": level}
        )
        return len(r.json()["candidates"][0]["edits"])

    assert await n("conservative") < await n("balanced")


async def test_provider_model_without_credentials(authed: AsyncClient) -> None:
    r = await authed.post("/api/v1/optimize/text", json={"text": TEXT, "model": "claude-opus-5-5"})
    assert r.status_code == 200
    body = r.json()
    assert body["measurement"]["status"] == "unavailable"
    assert body["measurement"]["error"]["code"] == "provider_not_configured"
    assert body["original_tokens"] is None
    candidate = body["candidates"][0]
    assert candidate["token_count"] is None
    assert candidate["edits"] and all(e["tokens_saved"] is None for e in candidate["edits"])


async def test_llm_not_configured(authed: AsyncClient) -> None:
    r = await authed.post(
        "/api/v1/optimize/text", json={"text": TEXT, "model": "gpt-4o", "use_llm": True}
    )
    body = r.json()
    assert body["llm"]["status"] == "not_configured"
    assert len(body["candidates"]) == 1


async def test_llm_candidate_is_measured_verified_and_reviewed(
    app: FastAPI, authed: AsyncClient
) -> None:
    rewrite = (
        "To finish the report, we're reviewing many files. "
        "The deadline is 5 March 2026, so we cannot wait."
    )
    fake = Fake(rewritten=rewrite)
    app.state.rewriter = fake
    r = await authed.post(
        "/api/v1/optimize/text", json={"text": TEXT, "model": "gpt-4o", "use_llm": True}
    )
    body = r.json()
    assert body["llm"]["status"] == "used"
    assert fake.calls == ["rewrite", "review"]
    llm = body["candidates"][1]
    assert llm["source"] == "llm"
    assert llm["text"] == rewrite
    assert llm["token_count"] == await count(authed, rewrite)
    assert llm["verification"]["verdict"] == "passed"
    assert llm["review"]["equivalent"] is True
    # The shorter verified result is recommended.
    rules = body["candidates"][0]
    expected = 1 if llm["token_count"] < rules["token_count"] else 0
    assert body["selected"] == expected


async def test_llm_rewrite_that_drops_a_negation_is_not_selected(
    app: FastAPI, authed: AsyncClient
) -> None:
    fake = Fake(rewritten="Finish the report by 5 March 2026; we can wait.")
    app.state.rewriter = fake
    r = await authed.post(
        "/api/v1/optimize/text", json={"text": TEXT, "model": "gpt-4o", "use_llm": True}
    )
    body = r.json()
    llm = body["candidates"][1]
    flagged = [e for e in llm["edits"] if e["issues"]]
    assert flagged and all(not e["default_accepted"] for e in flagged)
    assert body["selected"] == 0


async def test_llm_review_rejection_blocks_selection(app: FastAPI, authed: AsyncClient) -> None:
    review = ReviewOut(
        equivalent=False,
        issues=[
            ReviewIssue(
                kind="scope", original="files", rewritten="file", explanation="Plural lost."
            )
        ],
    )
    app.state.rewriter = Fake(rewritten="Done.", verdict=review)
    r = await authed.post(
        "/api/v1/optimize/text",
        json={"text": "We reviewed the files.", "model": "gpt-4o", "use_llm": True},
    )
    body = r.json()
    assert body["candidates"][1]["review"]["equivalent"] is False
    assert body["selected"] == 0


async def test_llm_failure_keeps_rule_result(app: FastAPI, authed: AsyncClient) -> None:
    app.state.rewriter = Fake(rewritten="", fail=LLMError("llm_refused", "Claude declined."))
    r = await authed.post(
        "/api/v1/optimize/text", json={"text": TEXT, "model": "gpt-4o", "use_llm": True}
    )
    body = r.json()
    assert body["llm"]["status"] == "failed"
    assert body["llm"]["error"]["code"] == "llm_refused"
    assert len(body["candidates"]) == 1


async def test_llm_skipped_for_long_text(app: FastAPI, authed: AsyncClient) -> None:
    fake = Fake(rewritten="x")
    app.state.rewriter = fake
    app.state.settings.optimizer_llm_max_chars = 50
    r = await authed.post(
        "/api/v1/optimize/text", json={"text": TEXT, "model": "gpt-4o", "use_llm": True}
    )
    assert r.json()["llm"]["status"] == "too_long"
    assert fake.calls == []


async def test_verify_counts_and_checks(authed: AsyncClient) -> None:
    r = await authed.post(
        "/api/v1/verify",
        json={"original": TEXT, "optimized": "We cannot wait.", "model": "gpt-4o"},
    )
    assert r.status_code == 200
    body = r.json()
    assert body["original_tokens"] == await count(authed, TEXT)
    assert body["optimized_tokens"] == await count(authed, "We cannot wait.")
    assert body["verification"]["verdict"] == "failed"
    assert any("5" in i for i in body["verification"]["issues"])
    assert body["review"] is None


async def test_verify_with_llm_review(app: FastAPI, authed: AsyncClient) -> None:
    fake = Fake(rewritten="")
    app.state.rewriter = fake
    r = await authed.post(
        "/api/v1/verify", json={"original": "Hi there.", "optimized": "Hi.", "use_llm": True}
    )
    body = r.json()
    assert body["llm"]["status"] == "used"
    assert body["review"]["equivalent"] is True
    assert body["original_tokens"] is None


async def test_limits_and_validation(app: FastAPI, authed: AsyncClient) -> None:
    app.state.settings.analyze_max_chars = 20
    r = await authed.post("/api/v1/optimize/text", json={"text": "x" * 21, "model": "gpt-4o"})
    assert r.status_code == 413
    r = await authed.post("/api/v1/optimize/text", json={"text": "hello", "model": "nope"})
    assert r.status_code == 422
    assert r.json()["error"]["code"] == "unknown_model"
    r = await authed.post(
        "/api/v1/optimize/text", json={"text": "hello", "model": "gpt-4o", "level": "max"}
    )
    assert r.status_code == 422
