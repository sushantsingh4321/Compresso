from __future__ import annotations

from collections.abc import AsyncIterator
from pathlib import Path

import pytest
from fastapi import FastAPI
from httpx import ASGITransport, AsyncClient

from app import models  # noqa: F401
from app.core.config import Settings
from app.core.db import Base
from app.main import create_app

ORIGIN = "http://localhost:3000"


@pytest.fixture
def settings(tmp_path: Path) -> Settings:
    return Settings(
        environment="test",
        database_url=f"sqlite+aiosqlite:///{tmp_path / 'test.db'}",
        allowed_origins=[ORIGIN],
        session_secret="test-session-secret-that-is-long-enough",  # type: ignore[arg-type]
        auth_rate_limit_attempts=5,
        # Shared, persistent cache so tokenizer files download once per machine.
        tokenizer_cache_dir=Path.home() / ".cache" / "compresso",
        anthropic_api_key=None,
    )


@pytest.fixture
async def app(settings: Settings) -> AsyncIterator[FastAPI]:
    application = create_app(settings)
    async with application.state.db.engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    yield application
    await application.state.db.dispose()


@pytest.fixture
async def client(app: FastAPI) -> AsyncIterator[AsyncClient]:
    async with AsyncClient(
        transport=ASGITransport(app=app),
        base_url="http://testserver",
        headers={"Origin": ORIGIN},
    ) as c:
        yield c


PASSWORD = "correct horse battery"


@pytest.fixture
async def authed(client: AsyncClient) -> AsyncClient:
    r = await client.post(
        "/api/v1/auth/signup", json={"email": "tok@example.com", "password": PASSWORD}
    )
    assert r.status_code == 201
    return client
