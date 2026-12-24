"""Private beta: invitations, feedback, measured savings, accuracy and onboarding."""

from __future__ import annotations

import json
from collections.abc import AsyncIterator
from datetime import timedelta
from urllib.parse import parse_qs, urlsplit

import pytest
from fastapi import FastAPI
from httpx import ASGITransport, AsyncClient
from sqlalchemy import select, update

from app.models import AuditEvent, Feedback, Invite, OptimizationEvent, User
from app.models._mixins import utcnow
from app.modules.verification.evaluation import evaluate
from tests.conftest import ORIGIN, PASSWORD
from tests.test_oauth import FakeProvider, _error, _flow, provider  # noqa: F401

TEXT = "In order to finish the report, we are in the process of reviewing a large number of files."


async def _make_admin(app: FastAPI, email: str = "tok@example.com") -> None:
    async with app.state.db.sessionmaker() as s:
        await s.execute(update(User).where(User.email == email).values(is_admin=True))
        await s.commit()


@pytest.fixture
async def guest(app: FastAPI) -> AsyncIterator[AsyncClient]:
    async with AsyncClient(
        transport=ASGITransport(app=app), base_url="http://testserver", headers={"Origin": ORIGIN}
    ) as c:
        yield c


@pytest.fixture
def invite_only(app: FastAPI) -> None:
    app.state.settings.signup_mode = "invite"


async def _signup(c: AsyncClient, email: str, code: str | None = None) -> dict[str, object]:
    body: dict[str, object] = {"email": email, "password": PASSWORD}
    if code is not None:
        body["invite_code"] = code
    r = await c.post("/api/v1/auth/signup", json=body)
    return {"status": r.status_code, **r.json()}


# --- invitations ------------------------------------------------------------------------


async def test_signup_mode_is_public(client: AsyncClient, app: FastAPI) -> None:
    assert (await client.get("/api/v1/auth/signup-mode")).json() == {"mode": "open"}
    app.state.settings.signup_mode = "invite"
    assert (await client.get("/api/v1/auth/signup-mode")).json() == {"mode": "invite"}


async def test_open_signup_ignores_invites(guest: AsyncClient) -> None:
    r = await _signup(guest, "free@example.com", "inv_not-a-real-code")
    assert r["status"] == 201


async def test_invite_only_signup(
    app: FastAPI, authed: AsyncClient, guest: AsyncClient, invite_only: None
) -> None:
    await _make_admin(app)
    r = await _signup(guest, "nobody@example.com")
    assert r["status"] == 403 and r["error"]["code"] == "invite_required"  # type: ignore[index]
    r = await _signup(guest, "nobody@example.com", "inv_wrong")
    assert r["status"] == 422 and r["error"]["code"] == "invite_invalid"  # type: ignore[index]

    created = await authed.post(
        "/api/v1/admin/invites", json={"max_uses": 1, "note": "first tester"}
    )
    assert created.status_code == 201, created.text
    body = created.json()
    code = body["code"]
    assert code.startswith("inv_") and body["link"].endswith(f"/signup?invite={code}")
    assert body["invite"]["status"] == "active" and body["invite"]["code_prefix"] == code[:8]

    assert (await _signup(guest, "tester@example.com", code))["status"] == 201
    again = await _signup(guest, "second@example.com", code)
    assert again["error"]["message"] == "This invitation has already been used."  # type: ignore[index]

    [item] = (await authed.get("/api/v1/admin/invites")).json()["items"]
    assert item["uses"] == 1 and item["status"] == "used" and item["accounts"] == 1
    assert "code" not in item and code not in json.dumps(item)
    async with app.state.db.sessionmaker() as s:
        invite = (await s.scalars(select(Invite))).one()
        assert invite.code_hash != code and code not in invite.code_hash
        user = (await s.scalars(select(User).where(User.email == "tester@example.com"))).one()
        assert user.invite_id == invite.id
        actions = [e.action for e in await s.scalars(select(AuditEvent))]
        assert "invite.create" in actions


async def test_invite_limits(
    app: FastAPI,
    authed: AsyncClient,
    guest: AsyncClient,
    invite_only: None,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    async def allow(_: str) -> bool:
        return True

    monkeypatch.setattr(app.state.auth_limiter, "hit", allow)  # many signups in one test
    await _make_admin(app)
    for_email = (
        await authed.post("/api/v1/admin/invites", json={"email": "Named@Example.com"})
    ).json()
    r = await _signup(guest, "someone-else@example.com", for_email["code"])
    assert "different email" in r["error"]["message"]  # type: ignore[index]
    assert (await _signup(guest, "named@example.com", for_email["code"]))["status"] == 201

    team = (await authed.post("/api/v1/admin/invites", json={"max_uses": 3})).json()
    assert (await _signup(guest, "a@example.com", team["code"]))["status"] == 201
    revoked = await authed.delete(f"/api/v1/admin/invites/{team['invite']['id']}")
    assert revoked.json()["status"] == "revoked" and revoked.json()["accounts"] == 1
    r = await _signup(guest, "b@example.com", team["code"])
    assert r["error"]["message"] == "This invitation was withdrawn."  # type: ignore[index]

    old = (await authed.post("/api/v1/admin/invites", json={"expires_in_days": 1})).json()
    async with app.state.db.sessionmaker() as s:
        await s.execute(update(Invite).values(expires_at=utcnow() - timedelta(minutes=1)))
        await s.commit()
    r = await _signup(guest, "c@example.com", old["code"])
    assert "expired" in r["error"]["message"]  # type: ignore[index]

    # A failed signup (email taken) gives the place back.
    fresh = (await authed.post("/api/v1/admin/invites", json={})).json()
    r = await _signup(guest, "tok@example.com", fresh["code"])
    assert r["status"] == 409
    listed = {i["id"]: i for i in (await authed.get("/api/v1/admin/invites")).json()["items"]}
    assert listed[fresh["invite"]["id"]]["uses"] == 0


async def test_invites_are_for_admins_only(authed: AsyncClient) -> None:
    assert (await authed.get("/api/v1/admin/invites")).status_code == 403
    assert (await authed.post("/api/v1/admin/invites", json={})).status_code == 403


async def test_oauth_signup_needs_an_invite(
    app: FastAPI,
    authed: AsyncClient,
    guest: AsyncClient,
    provider: FakeProvider,  # noqa: F811
    invite_only: None,
) -> None:
    await _make_admin(app)
    r = await _flow(guest, "google")
    assert _error(r) == "invite_required"

    code = (await authed.post("/api/v1/admin/invites", json={})).json()["code"]
    start = await guest.get("/api/v1/auth/oauth/google/start", params={"invite": code})
    state = parse_qs(urlsplit(start.headers["location"]).query)["state"][0]
    r = await guest.get(
        "/api/v1/auth/oauth/google/callback", params={"code": "the-code", "state": state}
    )
    assert r.status_code == 303 and _error(r) is None
    me = (await guest.get("/api/v1/auth/me")).json()
    assert me["user"]["email"] == "new@example.com"

    # Existing accounts sign in without an invite.
    await guest.post("/api/v1/auth/logout")
    r = await _flow(guest, "google")
    assert _error(r) is None


# --- feedback ---------------------------------------------------------------------------


async def test_feedback_round_trip(app: FastAPI, authed: AsyncClient) -> None:
    r = await authed.post(
        "/api/v1/feedback",
        json={"kind": "bug", "message": "  The export button is slow.  ", "page": "/workspace"},
    )
    assert r.status_code == 201, r.text
    assert r.json()["message"] == "The export button is slow." and r.json()["status"] == "new"

    r = await authed.post(
        "/api/v1/feedback",
        json={
            "kind": "result",
            "meaning": "changed",
            "rule_ids": ["phrase.in_order_to", "synonym.wordnet", "phrase.in_order_to"],
            "mode": "text",
            "level": "balanced",
            "model_id": "gpt-4o",
            "original_text": TEXT,
            "optimized_text": "To finish the report, we review files.",
        },
    )
    assert r.status_code == 201, r.text
    assert r.json()["rule_ids"] == ["phrase.in_order_to", "synonym.wordnet"]
    assert r.json()["includes_texts"] is True

    mine = (await authed.get("/api/v1/feedback")).json()
    assert [f["kind"] for f in mine] == ["result", "bug"]

    await _make_admin(app)
    listed = (await authed.get("/api/v1/admin/feedback", params={"kind": "result"})).json()
    assert listed["total"] == 1 and listed["items"][0]["original_text"] == TEXT
    assert listed["items"][0]["user_email"] == "tok@example.com"
    fid = listed["items"][0]["id"]
    r = await authed.patch(f"/api/v1/admin/feedback/{fid}", json={"status": "reviewed"})
    assert r.json()["status"] == "reviewed" and r.json()["reviewed_at"]
    assert (await authed.get("/api/v1/admin/feedback", params={"status": "new"})).json()[
        "total"
    ] == 1

    acc = (await authed.get("/api/v1/admin/metrics/accuracy")).json()
    assert acc["ratings"] == 1 and acc["changed"] == 1 and acc["kept"] == 0
    assert {f["rule_id"] for f in acc["flagged_rules"]} == {"phrase.in_order_to", "synonym.wordnet"}


@pytest.mark.parametrize(
    "body",
    [
        {"kind": "bug", "message": "x"},
        {"kind": "result"},
        {"kind": "idea", "message": "Add more", "meaning": "kept"},
        {"kind": "general", "message": "hello", "original_text": "secret"},
    ],
)
async def test_feedback_validation(authed: AsyncClient, body: dict[str, object]) -> None:
    assert (await authed.post("/api/v1/feedback", json=body)).status_code == 422


async def test_feedback_needs_sign_in(client: AsyncClient) -> None:
    r = await client.post("/api/v1/feedback", json={"kind": "bug", "message": "broken"})
    assert r.status_code == 401


# --- measured savings -------------------------------------------------------------------


async def test_optimizations_are_measured_without_text(app: FastAPI, authed: AsyncClient) -> None:
    secret = (await authed.post("/api/v1/developer/keys", json={"name": "k"})).json()["secret"]
    r = await authed.post("/api/v1/optimize/text", json={"text": TEXT, "model": "gpt-4o"})
    assert r.status_code == 200
    out = r.json()
    await authed.post(
        "/api/v1/optimize/prompt",
        json={"text": TEXT, "model": "gpt-4o", "level": "aggressive"},
        headers={"Authorization": f"Bearer {secret}"},
    )

    async with app.state.db.sessionmaker() as s:
        events = list(await s.scalars(select(OptimizationEvent)))
    assert {e.via for e in events} == {"web", "api"}
    web = next(e for e in events if e.via == "web")
    selected = out["candidates"][out["selected"]]
    assert web.original_tokens == out["original_tokens"]
    assert web.selected_tokens == selected["token_count"]
    assert web.edits_total == len(selected["edits"]) and web.characters == len(TEXT)
    for e in events:
        assert TEXT not in json.dumps({k: str(v) for k, v in vars(e).items()})

    await _make_admin(app)
    m = (await authed.get("/api/v1/admin/metrics/savings", params={"days": 7})).json()
    assert m["runs"] == 2 and m["workspaces"] == 1 and m["via_web"] == 1 and m["via_api"] == 1
    assert m["exact_runs"] == 2 and m["estimated_runs"] == 0
    original = sum(e.original_tokens or 0 for e in events)
    optimized = sum(e.selected_tokens or 0 for e in events)
    assert m["overall"]["original_tokens"] == original
    assert m["overall"]["optimized_tokens"] == optimized
    assert m["overall"]["saved_percent"] == round(100 * (original - optimized) / original, 1)
    assert {g["key"] for g in m["by_level"]} == {"balanced", "aggressive"}
    assert {g["key"] for g in m["by_mode"]} == {"text", "prompt"}
    assert m["saved_results"] == {"results": 0, "median_percent": None}
    assert m["truncated"] is False
    assert m["overall"]["tokenizers"] == 1

    export = (await authed.get("/api/v1/account/export")).json()
    assert len(export["optimization_measurements"]) == 2


async def test_metrics_are_for_admins_only(authed: AsyncClient) -> None:
    assert (await authed.get("/api/v1/admin/metrics/savings")).status_code == 403
    assert (await authed.get("/api/v1/admin/metrics/accuracy")).status_code == 403


# --- meaning evaluation -----------------------------------------------------------------


def test_meaning_evaluation_floor() -> None:
    """The labelled set must not get worse. Raise these numbers when the check improves."""
    report = evaluate()
    assert len(report.results) >= 70
    assert report.caught >= 32, [r.id for r in report.changed if not r.flagged]
    assert report.false_alarms <= 5, [r.id for r in report.same if r.flagged]
    for kind in ("negation", "number", "date", "constraint", "condition", "quantifier"):
        caught, total = report.by_change[kind]
        assert caught == total, kind


async def test_accuracy_report_includes_the_evaluation(app: FastAPI, authed: AsyncClient) -> None:
    await _make_admin(app)
    ev = (await authed.get("/api/v1/admin/metrics/accuracy")).json()["evaluation"]
    report = evaluate()
    assert ev["caught"] == report.caught and ev["changed"] == len(report.changed)
    assert len(ev["wrong"]) == sum(not r.correct for r in report.results)


# --- onboarding -------------------------------------------------------------------------


async def test_onboarding_follows_real_activity(authed: AsyncClient) -> None:
    def done(body: dict[str, object]) -> set[str]:
        return {s["id"] for s in body["steps"] if s["done"]}  # type: ignore[attr-defined]

    first = (await authed.get("/api/v1/onboarding")).json()
    assert first["dismissed"] is False and done(first) == set()
    assert [s["id"] for s in first["steps"]] == [
        "analyze",
        "optimize",
        "save",
        "compare",
        "project",
        "api_key",
        "provider_key",
    ]

    await authed.post(
        "/api/v1/analyze",
        json={
            "text": "hi",
            "models": ["gpt-4o"],
            "include_tokens": False,
            "include_insights": False,
        },
    )
    await authed.post("/api/v1/optimize/text", json={"text": TEXT, "model": "gpt-4o"})
    await authed.post("/api/v1/projects", json={"name": "Beta"})
    assert done((await authed.get("/api/v1/onboarding")).json()) == {
        "analyze",
        "optimize",
        "project",
    }

    r = await authed.put("/api/v1/onboarding", json={"dismissed": True})
    assert r.json()["dismissed"] is True
    r = await authed.put("/api/v1/onboarding", json={"dismissed": False})
    assert r.json()["dismissed"] is False


async def test_account_deletion_removes_beta_data(
    app: FastAPI, authed: AsyncClient, guest: AsyncClient
) -> None:
    await _make_admin(app)
    await authed.post("/api/v1/admin/invites", json={})
    await authed.post("/api/v1/feedback", json={"kind": "idea", "message": "More rules"})
    await authed.post("/api/v1/optimize/text", json={"text": TEXT, "model": "gpt-4o"})
    export = (await authed.get("/api/v1/account/export")).json()
    assert export["feedback"][0]["message"] == "More rules"
    r = await authed.post(
        "/api/v1/account/delete", json={"confirm_email": "tok@example.com", "password": PASSWORD}
    )
    assert r.status_code == 204, r.text
    async with app.state.db.sessionmaker() as s:
        assert list(await s.scalars(select(Feedback))) == []
        assert list(await s.scalars(select(OptimizationEvent))) == []
        invite = (await s.scalars(select(Invite))).one()  # kept; creator forgotten
        assert invite.created_by is None


async def test_savings_never_add_tokens_from_different_tokenizers(
    app: FastAPI, authed: AsyncClient
) -> None:
    for model in ("gpt-4o", "gpt-4"):
        r = await authed.post("/api/v1/optimize/text", json={"text": TEXT, "model": model})
        assert r.status_code == 200, r.text
    await _make_admin(app)
    m = (await authed.get("/api/v1/admin/metrics/savings")).json()
    overall = m["overall"]
    assert overall["runs"] == 2 and overall["tokenizers"] == 2
    assert overall["original_tokens"] is None and overall["saved_percent"] is None
    assert overall["median_percent"] is not None  # per-run percentages have no unit
    by_tok = {g["key"]: g for g in m["by_tokenizer"]}
    assert len(by_tok) == 2
    assert all(g["tokenizers"] == 1 and g["saved_percent"] is not None for g in by_tok.values())
