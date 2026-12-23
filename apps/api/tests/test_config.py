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
