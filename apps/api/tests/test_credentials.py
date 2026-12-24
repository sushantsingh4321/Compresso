"""Bring your own key: encryption, the credentials API, and how keys are used."""

from __future__ import annotations

import json
from typing import Any

import httpx2
import pytest
from fastapi import FastAPI
from httpx import AsyncClient
from pydantic import SecretStr
from sqlalchemy import select

from app.core.config import Settings
from app.core.crypto import CredentialCipher, CredentialsUnavailable, DecryptionFailed
from app.models import AuditEvent, ProviderCredential
from app.modules.credentials import resolve
from app.modules.optimization.llm import ReviewOut

SECRET = "a-credentials-master-secret-for-tests-only"
KEY = "sk-ant-api03-" + "x" * 80 + "AbCd"


# --- encryption ------------------------------------------------------------------------


def test_seal_and_open_round_trip() -> None:
    cipher = CredentialCipher.from_secrets(SECRET, 1)
    sealed = cipher.seal(KEY, "workspace:1:provider:anthropic")
    assert KEY.encode() not in sealed.ciphertext + sealed.wrapped_key
    assert cipher.open(sealed, "workspace:1:provider:anthropic") == KEY


def test_ciphertext_is_bound_to_its_workspace_and_provider() -> None:
    cipher = CredentialCipher.from_secrets(SECRET, 1)
    sealed = cipher.seal(KEY, "workspace:1:provider:anthropic")
    with pytest.raises(DecryptionFailed):
        cipher.open(sealed, "workspace:2:provider:anthropic")


def test_tampering_is_detected() -> None:
    cipher = CredentialCipher.from_secrets(SECRET, 1)
    sealed = cipher.seal(KEY, "ctx")
    flipped = bytes([sealed.ciphertext[0] ^ 1]) + sealed.ciphertext[1:]
    with pytest.raises(DecryptionFailed):
        cipher.open(type(sealed)(1, sealed.wrapped_key, sealed.nonce, flipped), "ctx")


def test_rotation_keeps_old_keys_readable() -> None:
    old = CredentialCipher.from_secrets(SECRET, 1).seal(KEY, "ctx")
    rotated = CredentialCipher.from_secrets(
        "another-master-secret-of-enough-length!", 2, {1: SECRET}
    )
    assert rotated.open(old, "ctx") == KEY
    assert rotated.seal(KEY, "ctx").key_version == 2
    without_old = CredentialCipher.from_secrets("another-master-secret-of-enough-length!", 2)
    with pytest.raises(CredentialsUnavailable):
        without_old.open(old, "ctx")


def test_short_master_secret_is_refused() -> None:
    with pytest.raises(ValueError, match="32"):
        CredentialCipher.from_secrets("short", 1)


# --- API -----------------------------------------------------------------------------


class FakeAnthropic:
    """Stands in for api.anthropic.com/v1/models."""

    def __init__(self) -> None:
        self.valid = {KEY}
        self.calls: list[str] = []

    def handler(self, request: httpx2.Request) -> httpx2.Response:
        self.calls.append(request.url.path)
        sent = request.headers.get("x-api-key") or request.headers.get(
            "authorization", ""
        ).removeprefix("Bearer ")
        if sent not in self.valid:
            return httpx2.Response(
                401,
                json={
                    "type": "error",
                    "error": {"type": "authentication_error", "message": "invalid x-api-key"},
                },
            )
        return httpx2.Response(
            200,
            json={
                "data": [
                    {
                        "type": "model",
                        "id": "claude-opus-5-5",
                        "display_name": "Claude Opus 5.5",
                        "created_at": "2026-01-01T00:00:00Z",
                    }
                ],
                "has_more": False,
                "first_id": "claude-opus-5-5",
                "last_id": "claude-opus-5-5",
            },
        )


@pytest.fixture
def settings(settings: Settings) -> Settings:
    return settings.model_copy(update={"credentials_secret": SecretStr(SECRET)})


@pytest.fixture
def anthropic_api(app: FastAPI) -> FakeAnthropic:
    fake = FakeAnthropic()
    app.state.anthropic_http_client = httpx2.AsyncClient(
        transport=httpx2.MockTransport(fake.handler)
    )
    return fake


async def test_disabled_without_a_master_secret(app: FastAPI, authed: AsyncClient) -> None:
    app.state.credential_cipher = None
    body = (await authed.get("/api/v1/credentials")).json()
    assert body["enabled"] is False
    r = await authed.put("/api/v1/credentials/anthropic", json={"api_key": KEY})
    assert r.status_code == 503 and r.json()["error"]["code"] == "credentials_not_configured"


async def test_add_check_and_never_return_the_key(
    app: FastAPI, authed: AsyncClient, anthropic_api: FakeAnthropic
) -> None:
    before = (await authed.get("/api/v1/credentials")).json()
    assert before["enabled"] is True
    assert before["items"][0] | {"used_for": []} == {
        "provider": "anthropic",
        "status": "none",
        "hint": None,
        "created_at": None,
        "updated_at": None,
        "used_for": [],
    }

    r = await authed.put("/api/v1/credentials/anthropic", json={"api_key": f"  {KEY}  "})
    assert r.status_code == 200, r.text
    assert r.json()["status"] == "active" and r.json()["hint"] == "AbCd"
    assert anthropic_api.calls == ["/v1/models"]
    listed = (await authed.get("/api/v1/credentials")).text
    assert KEY not in listed and KEY not in r.text

    async with app.state.db.sessionmaker() as db:
        row = (await db.scalars(select(ProviderCredential))).one()
        assert KEY.encode() not in row.ciphertext and KEY.encode() not in row.wrapped_key
        events = list(await db.scalars(select(AuditEvent)))
        assert [e.action for e in events] == ["credential.add"]
        assert KEY not in (events[0].details or "")


async def test_rejected_and_malformed_keys(
    authed: AsyncClient, anthropic_api: FakeAnthropic
) -> None:
    r = await authed.put("/api/v1/credentials/anthropic", json={"api_key": "sk-proj-" + "y" * 40})
    assert r.status_code == 422 and r.json()["error"]["code"] == "invalid_provider_key"
    assert anthropic_api.calls == []  # not sent anywhere
    r = await authed.put("/api/v1/credentials/anthropic", json={"api_key": "sk-ant-" + "z" * 40})
    assert r.status_code == 422 and r.json()["error"]["code"] == "invalid_provider_key"
    assert (await authed.get("/api/v1/credentials")).json()["items"][0]["status"] == "none"


async def test_replace_and_delete(authed: AsyncClient, anthropic_api: FakeAnthropic) -> None:
    other = "sk-ant-api03-" + "q" * 80 + "WxYz"
    anthropic_api.valid.add(other)
    await authed.put("/api/v1/credentials/anthropic", json={"api_key": KEY})
    r = await authed.put("/api/v1/credentials/anthropic", json={"api_key": other})
    assert r.json()["hint"] == "WxYz"
    assert (await authed.delete("/api/v1/credentials/anthropic")).status_code == 204
    assert (await authed.get("/api/v1/credentials")).json()["items"][0]["status"] == "none"
    r = await authed.delete("/api/v1/credentials/anthropic")
    assert r.status_code == 404


async def test_unreadable_after_master_key_change(
    app: FastAPI, authed: AsyncClient, anthropic_api: FakeAnthropic
) -> None:
    await authed.put("/api/v1/credentials/anthropic", json={"api_key": KEY})
    app.state.credential_cipher = CredentialCipher.from_secrets("x" * 40, 2)
    item = (await authed.get("/api/v1/credentials")).json()["items"][0]
    assert item["status"] == "unreadable"
    caps = (await authed.get("/api/v1/optimize/capabilities")).json()
    assert caps["llm"]["available"] is False


async def test_needs_a_signed_in_session(client: AsyncClient) -> None:
    assert (await client.get("/api/v1/credentials")).status_code == 401
    r = await client.put("/api/v1/credentials/anthropic", json={"api_key": KEY})
    assert r.status_code == 401


# --- using the key ----------------------------------------------------------------------


class FakeRewriter:
    def __init__(self, api_key: str, model: str, owner: str = "server") -> None:
        self.api_key = api_key
        self.model = model
        self.owner = owner

    async def rewrite(self, text: str, *_: Any) -> str:
        return "To plan, we met."

    async def review(self, *_: Any) -> ReviewOut:
        return ReviewOut(equivalent=True, issues=[])

    async def aclose(self) -> None:
        return None


async def test_own_key_enables_claude_and_is_not_metered(
    authed: AsyncClient, anthropic_api: FakeAnthropic, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(resolve, "AnthropicRewriter", FakeRewriter)
    caps = (await authed.get("/api/v1/optimize/capabilities")).json()
    assert caps["llm"] | {"detail": ""} == {
        "available": False,
        "model": None,
        "key": "none",
        "detail": "",
    }
    models = {m["id"]: m for m in (await authed.get("/api/v1/models")).json()["models"]}
    assert models["claude-opus-5-5"]["availability"] == "needs_credentials"

    await authed.put("/api/v1/credentials/anthropic", json={"api_key": KEY})

    caps = (await authed.get("/api/v1/optimize/capabilities")).json()
    assert caps["llm"]["available"] is True and caps["llm"]["key"] == "workspace"
    models = {m["id"]: m for m in (await authed.get("/api/v1/models")).json()["models"]}
    assert models["claude-opus-5-5"]["availability"] == "available"
    assert "your Anthropic key" in models["claude-opus-5-5"]["availability_detail"]

    r = await authed.post(
        "/api/v1/optimize/text",
        json={"text": "In order to plan, we met.", "model": "gpt-4o", "use_llm": True},
    )
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["llm"]["status"] == "used"
    assert [c["source"] for c in body["candidates"]] == ["rules", "llm"]
    meters = {m["metric"]: m["used"] for m in (await authed.get("/api/v1/plan")).json()["meters"]}
    assert meters["optimize"] == 1 and meters["claude"] == 0


async def test_export_lists_keys_without_secrets_and_delete_removes_them(
    app: FastAPI, authed: AsyncClient, anthropic_api: FakeAnthropic
) -> None:
    await authed.put("/api/v1/credentials/anthropic", json={"api_key": KEY})
    export = await authed.get("/api/v1/account/export")
    assert KEY not in export.text
    assert json.loads(export.text)["provider_keys"][0]["hint"] == "AbCd"
    r = await authed.post(
        "/api/v1/account/delete",
        json={"confirm_email": "tok@example.com", "password": "correct horse battery"},
    )
    assert r.status_code == 204, r.text
    async with app.state.db.sessionmaker() as db:
        assert list(await db.scalars(select(ProviderCredential))) == []
