"""Application settings, loaded from environment variables (prefix ``COMPRESSO_``)."""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path
from typing import Annotated, Literal

from pydantic import Field, SecretStr, field_validator
from pydantic_settings import BaseSettings, NoDecode, SettingsConfigDict

Environment = Literal["development", "test", "staging", "production"]


#: Every versioned endpoint lives under this path.
API_V1_PREFIX = "/api/v1"


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_prefix="COMPRESSO_",
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    environment: Environment = "development"
    app_name: str = "Compresso API"
    version: str = "0.1.0"
    log_level: str = "INFO"
    log_json: bool = False

    database_url: str = "postgresql+asyncpg://compresso:compresso@localhost:5432/compresso"
    database_echo: bool = False

    # Origins allowed to make state-changing, cookie-authenticated requests.
    # In normal operation the browser talks to the API through the Next.js rewrite,
    # so this is the web app's origin.
    allowed_origins: Annotated[list[str], NoDecode] = Field(
        default_factory=lambda: ["http://localhost:3000"]
    )

    session_cookie_name: str = "compresso_session"
    session_ttl_hours: int = 24 * 14
    session_cookie_secure: bool = False
    # Server-side pepper mixed into session-token hashes. Must be set outside development.
    session_secret: SecretStr = SecretStr("dev-only-insecure-session-secret-change-me")

    # Tokenizer assets (Gemma, Llama, tiktoken encodings) are cached here.
    tokenizer_cache_dir: Path = Field(default_factory=lambda: Path.home() / ".cache" / "compresso")
    # Download public tokenizer assets on first use. Disable in production images,
    # which pre-fetch them at build time (scripts/fetch_tokenizers.py).
    tokenizer_auto_download: bool = True
    # Provider credentials used for provider-reported token counts.
    anthropic_api_key: SecretStr | None = None
    analyze_max_chars: int = 100_000
    analyze_rate_limit_per_minute: int = 120

    # Optimization. Claude rewriting runs only with anthropic_api_key set.
    optimize_rate_limit_per_minute: int = 120
    optimizer_llm_model: str = "claude-opus-5-5"
    optimizer_llm_max_chars: int = 20_000
    llm_rate_limit_per_minute: int = 10

    # Uploaded documents are read in memory for their text and never stored.
    document_max_bytes: int = 5 * 1024 * 1024

    # The web app's public URL. OAuth callbacks return through its /api rewrite,
    # so the session cookie is first-party.
    public_web_url: str = "http://localhost:3000"
    # OAuth sign-in. A provider is offered only when both its values are set.
    oauth_google_client_id: str | None = None
    oauth_google_client_secret: SecretStr | None = None
    oauth_github_client_id: str | None = None
    oauth_github_client_secret: SecretStr | None = None

    # Developer API keys (Authorization: Bearer cmp_...).
    api_key_rate_limit_per_minute: int = 60
    api_keys_per_workspace: int = 25
    api_usage_retention_days: int = 90

    auth_rate_limit_attempts: int = 10
    auth_rate_limit_window_seconds: int = 300

    @field_validator("allowed_origins", mode="before")
    @classmethod
    def _split_origins(cls, value: object) -> object:
        if isinstance(value, str):
            return [o.strip().rstrip("/") for o in value.split(",") if o.strip()]
        return value

    @property
    def is_production_like(self) -> bool:
        return self.environment in ("staging", "production")

    def validate_for_runtime(self) -> None:
        """Refuse to start staging/production with development defaults."""
        if not self.is_production_like:
            return
        problems: list[str] = []
        if self.session_secret.get_secret_value().startswith("dev-only"):
            problems.append("COMPRESSO_SESSION_SECRET must be set")
        if len(self.session_secret.get_secret_value()) < 32:
            problems.append("COMPRESSO_SESSION_SECRET must be at least 32 characters")
        if not self.session_cookie_secure:
            problems.append("COMPRESSO_SESSION_COOKIE_SECURE must be true")
        if problems:
            raise RuntimeError("Invalid configuration: " + "; ".join(problems))


@lru_cache
def get_settings() -> Settings:
    return Settings()
