import pytest

from app.core.config import Settings


def test_production_refuses_dev_defaults() -> None:
    with pytest.raises(RuntimeError, match="SESSION_SECRET"):
        Settings(environment="production").validate_for_runtime()


def test_production_requires_secure_cookie() -> None:
    s = Settings(
        environment="production",
        session_secret="x" * 40,  # type: ignore[arg-type]
        session_cookie_secure=False,
    )
    with pytest.raises(RuntimeError, match="COOKIE_SECURE"):
        s.validate_for_runtime()


def test_origins_accept_comma_separated_env(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("COMPRESSO_ALLOWED_ORIGINS", "https://a.example, https://b.example")
    assert Settings().allowed_origins == ["https://a.example", "https://b.example"]


def test_production_requires_https_urls() -> None:
    base = {"environment": "production", "session_secret": "x" * 40, "session_cookie_secure": True}
    with pytest.raises(RuntimeError, match="PUBLIC_WEB_URL") as info:
        Settings(**base).validate_for_runtime()  # type: ignore[arg-type]
    assert "ALLOWED_ORIGINS" in str(info.value)
    Settings(
        **base,  # type: ignore[arg-type]
        public_web_url="https://compresso.example",
        allowed_origins=["https://compresso.example"],
    ).validate_for_runtime()


def test_database_password_is_applied_and_encoded() -> None:
    s = Settings(
        database_url="postgresql+asyncpg://compresso@db.internal:5432/compresso?ssl=require",
        database_password="p@ss:w%rd/1",  # type: ignore[arg-type]
    )
    assert s.database_dsn == (
        "postgresql+asyncpg://compresso:p%40ss%3Aw%25rd%2F1@db.internal:5432/compresso?ssl=require"
    )
    assert Settings(database_url="sqlite+aiosqlite://").database_dsn == "sqlite+aiosqlite://"


def test_empty_optional_secrets_are_unset() -> None:
    s = Settings(anthropic_api_key="", redis_url=" ", oauth_github_client_secret="")  # type: ignore[arg-type]
    assert (
        s.anthropic_api_key is None and s.redis_url is None and s.oauth_github_client_secret is None
    )
