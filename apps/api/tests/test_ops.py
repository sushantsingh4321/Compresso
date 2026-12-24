from __future__ import annotations

import uuid
from datetime import timedelta

import fakeredis
import pytest
from fastapi import FastAPI
from httpx import AsyncClient
from pydantic import SecretStr
from redis.exceptions import ConnectionError as RedisConnectionError
from sqlalchemy import func, select, update

from app.core.config import Settings
from app.core.rate_limit import RedisRateLimiter
from app.main import create_app
from app.models import ApiUsage, OptimizationEvent, OptimizationRun, UserSession, Workspace
from app.models._mixins import utcnow
from scripts.maintenance import run as maintenance
from tests.test_history import run_body


async def test_redis_limiter_counts_and_resets() -> None:
    redis = fakeredis.FakeAsyncRedis()
    a = RedisRateLimiter(redis, "t", limit=2, window_seconds=60)
    b = RedisRateLimiter(redis, "t", limit=2, window_seconds=60)  # another replica
    assert await a.hit("k") is True
    assert await b.hit("k") is True
    assert await a.hit("k") is False  # shared count
    assert await a.hit("other") is True
    await b.reset("k")
    assert await a.hit("k") is True
    ttl = await redis.ttl(a._key("k"))
    assert 0 < ttl <= 61


async def test_redis_limiter_fails_open(monkeypatch: pytest.MonkeyPatch) -> None:
    redis = fakeredis.FakeAsyncRedis()
    limiter = RedisRateLimiter(redis, "t", limit=1, window_seconds=60)

    def broken(*_: object, **__: object) -> object:
        raise RedisConnectionError("down")

    monkeypatch.setattr(redis, "pipeline", broken)
    monkeypatch.setattr(redis, "delete", broken)
    assert await limiter.hit("k") is True
    assert await limiter.hit("k") is True
    await limiter.reset("k")  # does not raise


def test_app_uses_redis_when_configured(settings: Settings) -> None:
    app = create_app(
        settings.model_copy(update={"redis_url": SecretStr("redis://localhost:6390/0")})
    )
    assert isinstance(app.state.auth_limiter, RedisRateLimiter)
    assert app.state.auth_limiter.limit == settings.auth_rate_limit_attempts
    assert isinstance(app.state.api_key_limiter, RedisRateLimiter)


async def test_maintenance_purges(authed: AsyncClient, app: FastAPI, settings: Settings) -> None:
    keep = (await authed.post("/api/v1/history", json=run_body())).json()
    old = (await authed.post("/api/v1/history", json=run_body())).json()
    secret = (await authed.post("/api/v1/developer/keys", json={"name": "k"})).json()["secret"]
    analyze = {
        "text": "hi",
        "models": ["gpt-4o"],
        "include_tokens": False,
        "include_insights": False,
    }
    await authed.post(
        "/api/v1/analyze", json=analyze, headers={"Authorization": f"Bearer {secret}"}
    )
    for _ in range(2):
        await authed.post(
            "/api/v1/optimize/text", json={"text": "In order to go, we left.", "model": "gpt-4o"}
        )
    await authed.post("/api/v1/auth/logout")
    await authed.post(
        "/api/v1/auth/login", json={"email": "tok@example.com", "password": "correct horse battery"}
    )

    async with app.state.db.sessionmaker() as s:
        await s.execute(
            update(OptimizationRun)
            .where(OptimizationRun.id == uuid.UUID(old["id"]))
            .values(created_at=utcnow() - timedelta(days=10))
        )
        await s.execute(update(ApiUsage).values(created_at=utcnow() - timedelta(days=200)))
        first = await s.scalar(select(OptimizationEvent.id).limit(1))
        await s.execute(
            update(OptimizationEvent)
            .where(OptimizationEvent.id == first)
            .values(created_at=utcnow() - timedelta(days=400))
        )
        # The logged-out session was revoked two days ago.
        await s.execute(
            update(UserSession)
            .where(UserSession.revoked_at.is_not(None))
            .values(revoked_at=utcnow() - timedelta(days=2))
        )
        await s.commit()

    # Without a retention setting, results are kept; old sessions and usage go.
    assert await maintenance(settings) == {
        "sessions": 1,
        "saved_results": 0,
        "api_usage": 1,
        "measurements": 1,
        "errors": 0,
    }
    async with app.state.db.sessionmaker() as s:
        await s.execute(update(Workspace).values(history_retention_days=7))
        await s.commit()
    assert await maintenance(settings) == {
        "sessions": 0,
        "saved_results": 1,
        "api_usage": 0,
        "measurements": 0,
        "errors": 0,
    }
    async with app.state.db.sessionmaker() as s:
        assert await s.scalar(select(func.count()).select_from(OptimizationRun)) == 1
        assert await s.scalar(select(func.count()).select_from(ApiUsage)) == 0
        assert await s.scalar(select(func.count()).select_from(OptimizationEvent)) == 1
        assert await s.scalar(select(func.count()).select_from(UserSession)) == 1
    assert (await authed.get(f"/api/v1/history/{keep['id']}")).status_code == 200


async def test_api_security_headers(client: AsyncClient, settings: Settings) -> None:
    r = await client.get("/api/v1/health/live")
    assert r.headers["x-content-type-options"] == "nosniff"
    assert r.headers["content-security-policy"] == "default-src 'none'; frame-ancestors 'none'"
    assert "strict-transport-security" not in r.headers
    secure = create_app(settings.model_copy(update={"hsts": True}))
    from httpx import ASGITransport

    async with AsyncClient(transport=ASGITransport(app=secure), base_url="http://t") as c:
        r = await c.get("/api/v1/health/live")
        assert r.headers["strict-transport-security"].startswith("max-age=63072000")
