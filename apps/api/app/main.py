"""FastAPI application factory."""

from __future__ import annotations

import os
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI
from redis.asyncio import Redis

from app.api.v1.router import api_router
from app.core.config import Settings, get_settings
from app.core.crypto import CredentialCipher
from app.core.csrf import OriginCheckMiddleware
from app.core.db import Database
from app.core.errors import install_error_handlers
from app.core.headers import SecurityHeadersMiddleware
from app.core.logging import RequestContextMiddleware, configure_logging
from app.core.monitoring import RequestStats
from app.core.rate_limit import InMemoryRateLimiter, RateLimiter, RedisRateLimiter
from app.modules.developer.usage import UsageMiddleware
from app.modules.optimization.llm import AnthropicRewriter
from app.modules.tokenization.assets import AssetStore
from app.modules.tokenization.registry import TokenizerRegistry


def create_app(settings: Settings | None = None) -> FastAPI:
    settings = settings or get_settings()
    settings.validate_for_runtime()
    configure_logging(settings.log_level, json=settings.log_json)

    database = Database(settings.database_dsn, echo=settings.database_echo)

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        yield
        if app.state.oauth_http is not None:
            await app.state.oauth_http.aclose()
        if app.state.redis is not None:
            await app.state.redis.aclose()
        await database.dispose()

    app = FastAPI(
        title=settings.app_name,
        version=settings.version,
        description="Compresso — Same Meaning. Fewer Tokens.",
        lifespan=lifespan,
        docs_url="/api/docs",
        redoc_url=None,
        openapi_url="/api/openapi.json",
    )
    app.state.settings = settings
    app.state.db = database
    redis = Redis.from_url(settings.redis_url.get_secret_value()) if settings.redis_url else None
    app.state.redis = redis

    def limiter(name: str, limit: int, window_seconds: int = 60) -> RateLimiter:
        if redis is not None:
            return RedisRateLimiter(redis, name, limit, window_seconds)
        return InMemoryRateLimiter(limit=limit, window_seconds=window_seconds)

    app.state.auth_limiter = limiter(
        "auth", settings.auth_rate_limit_attempts, settings.auth_rate_limit_window_seconds
    )
    app.state.analyze_limiter = limiter("analyze", settings.analyze_rate_limit_per_minute)
    app.state.optimize_limiter = limiter("optimize", settings.optimize_rate_limit_per_minute)
    app.state.llm_limiter = limiter("llm", settings.llm_rate_limit_per_minute)
    app.state.api_key_limiter = limiter("api_key", settings.api_key_rate_limit_per_minute)
    app.state.client_error_limiter = limiter(
        "client_error", settings.client_error_rate_limit_per_minute
    )
    app.state.request_stats = RequestStats()

    anthropic_key = (
        settings.anthropic_api_key.get_secret_value() if settings.anthropic_api_key else None
    )
    app.state.tokenizers = TokenizerRegistry(
        AssetStore(settings.tokenizer_cache_dir, auto_download=settings.tokenizer_auto_download),
        anthropic_key,
    )
    app.state.rewriter = (
        AnthropicRewriter(anthropic_key, settings.optimizer_llm_model) if anthropic_key else None
    )
    app.state.llm_model = settings.optimizer_llm_model
    # Users' own provider keys: stored only when a master secret is configured.
    app.state.credential_cipher = (
        CredentialCipher.from_secrets(
            settings.credentials_secret.get_secret_value(),
            settings.credentials_key_version,
            settings.previous_credentials_secrets(),
        )
        if settings.credentials_secret
        else None
    )
    # Outbound client for checking provider keys; None uses the SDK default (tests
    # replace it with a mock transport).
    app.state.anthropic_http_client = None
    app.state.byok_clients = None
    # Outbound client for OAuth token and profile requests; created on first use.
    app.state.oauth_http = None
    # tiktoken caches its encoding files here too (read at first use).
    os.environ.setdefault("TIKTOKEN_CACHE_DIR", str(settings.tokenizer_cache_dir / "tiktoken"))

    install_error_handlers(app)
    # Order: last added runs first. Request context must wrap everything.
    app.add_middleware(UsageMiddleware)
    app.add_middleware(
        OriginCheckMiddleware,
        allowed_origins=settings.allowed_origins,
        cookie_name=settings.session_cookie_name,
    )
    app.add_middleware(SecurityHeadersMiddleware, hsts=settings.hsts)
    app.add_middleware(RequestContextMiddleware)
    app.include_router(api_router)
    return app


app = create_app()
