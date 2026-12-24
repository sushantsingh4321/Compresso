"""Application settings, loaded from environment variables (prefix ``COMPRESSO_``)."""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path
from typing import Annotated, Literal

from pydantic import Field, SecretStr, field_validator
from pydantic_settings import BaseSettings, NoDecode, SettingsConfigDict
from sqlalchemy.engine import make_url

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
    #: Overrides the password in database_url, so the URL can be plain configuration and
    #: the password a secret (as on AWS, where it comes from Secrets Manager).
    database_password: SecretStr | None = None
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

    # Users' own provider API keys ("bring your own key") are stored encrypted with a
    # master key derived from this secret (at least 32 characters). Unset: users cannot
    # add keys. To rotate: raise the version, set the new secret, and list the old one
    # as "1:<old secret>" in credentials_previous_secrets (comma-separated).
    credentials_secret: SecretStr | None = None
    credentials_key_version: int = 1
    credentials_previous_secrets: SecretStr | None = None

    # Send Strict-Transport-Security. Only when the API is reached over HTTPS only.
    hsts: bool = False

    # Shared rate-limit store. Required to run more than one API replica.
    redis_url: SecretStr | None = None

    # Developer API keys (Authorization: Bearer cmp_...).
    api_key_rate_limit_per_minute: int = 60
    api_keys_per_workspace: int = 25
    api_usage_retention_days: int = 90

    # Private beta. "invite": new accounts (password or Google/GitHub) need an invitation
    # an administrator created. "open": anyone can sign up.
    signup_mode: Literal["open", "invite"] = "open"
    # Counts (never text) recorded for each optimization, used to measure real savings.
    optimization_metrics_retention_days: int = 365

    auth_rate_limit_attempts: int = 10
    auth_rate_limit_window_seconds: int = 300

    @field_validator("allowed_origins", mode="before")
    @classmethod
    def _split_origins(cls, value: object) -> object:
        if isinstance(value, str):
            return [o.strip().rstrip("/") for o in value.split(",") if o.strip()]
        return value

    @field_validator(
        "database_password",
        "anthropic_api_key",
        "credentials_secret",
        "credentials_previous_secrets",
        "redis_url",
        "oauth_google_client_id",
        "oauth_google_client_secret",
        "oauth_github_client_id",
        "oauth_github_client_secret",
        mode="before",
    )
    @classmethod
    def _empty_is_unset(cls, value: object) -> object:
        # Secret stores and env files often hold "" for "not configured".
        return None if isinstance(value, str) and not value.strip() else value

    @property
    def database_dsn(self) -> str:
        """database_url with database_password applied, if set."""
        if self.database_password is None:
            return self.database_url
        url = make_url(self.database_url).set(password=self.database_password.get_secret_value())
        return url.render_as_string(hide_password=False)

    def previous_credentials_secrets(self) -> dict[int, str]:
        if self.credentials_previous_secrets is None:
            return {}
        out: dict[int, str] = {}
        for item in self.credentials_previous_secrets.get_secret_value().split(","):
            version, _, secret = item.strip().partition(":")
            if not version.isdigit() or not secret:
                raise ValueError(
                    'COMPRESSO_CREDENTIALS_PREVIOUS_SECRETS must look like "1:<secret>,2:<secret>"'
                )
            out[int(version)] = secret
        return out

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
        if not self.public_web_url.startswith("https://"):
            problems.append("COMPRESSO_PUBLIC_WEB_URL must be an https:// URL")
        if any(not o.startswith("https://") for o in self.allowed_origins):
            problems.append("COMPRESSO_ALLOWED_ORIGINS must all be https:// origins")
        secret = self.credentials_secret
        if secret is not None and len(secret.get_secret_value()) < 32:
            problems.append("COMPRESSO_CREDENTIALS_SECRET must be at least 32 characters")
        if problems:
            raise RuntimeError("Invalid configuration: " + "; ".join(problems))


@lru_cache
def get_settings() -> Settings:
    return Settings()
