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

    # Outside development, insecure defaults are refused at startup.
    environment: Environment = "development"
    # Title of the OpenAPI document.
    app_name: str = "Compresso API"
    # Reported by /api/v1/health/live and in the OpenAPI document.
    version: str = "0.1.0"
    # Python logging level: DEBUG, INFO, WARNING or ERROR.
    log_level: str = "INFO"
    # One JSON object per log line (for CloudWatch and other collectors).
    log_json: bool = False

    # SQLAlchemy async URL: postgresql+asyncpg://... or sqlite+aiosqlite:///path.
    database_url: str = "postgresql+asyncpg://compresso:compresso@localhost:5432/compresso"
    #: Overrides the password in database_url, so the URL can be plain configuration and
    #: the password a secret (as on AWS, where it comes from Secrets Manager).
    database_password: SecretStr | None = None
    # Log every SQL statement. Development only: it is verbose.
    database_echo: bool = False

    # Origins allowed to make state-changing, cookie-authenticated requests.
    # In normal operation the browser talks to the API through the Next.js rewrite,
    # so this is the web app's origin.
    allowed_origins: Annotated[list[str], NoDecode] = Field(
        default_factory=lambda: ["http://localhost:3000"]
    )

    # Name of the sign-in cookie.
    session_cookie_name: str = "compresso_session"
    # How long a sign-in lasts.
    session_ttl_hours: int = 24 * 14
    # Send the cookie only over HTTPS. Must be true outside development.
    session_cookie_secure: bool = False
    # Server-side pepper mixed into session-token hashes. Must be set outside development.
    session_secret: SecretStr = SecretStr("dev-only-insecure-session-secret-change-me")

    # Tokenizer assets (Gemma, Llama, tiktoken encodings) are cached here.
    tokenizer_cache_dir: Path = Field(default_factory=lambda: Path.home() / ".cache" / "compresso")
    # Download public tokenizer assets on first use. Disable in production images,
    # which pre-fetch them at build time (scripts/fetch_tokenizers.py).
    tokenizer_auto_download: bool = True
    # The server's Anthropic key: Claude token counts, rewrites and reviews for workspaces
    # that haven't added their own.
    anthropic_api_key: SecretStr | None = None
    # Longest text accepted for counting, optimizing and saving.
    analyze_max_chars: int = 100_000
    # Token-count requests per minute, per user.
    analyze_rate_limit_per_minute: int = 120

    # Optimize and verify requests per minute, per user.
    optimize_rate_limit_per_minute: int = 120
    # Claude model used for rewrites and meaning reviews.
    optimizer_llm_model: str = "claude-opus-5-5"
    # Longest text sent for a Claude rewrite.
    optimizer_llm_max_chars: int = 20_000
    # Claude rewrites and reviews per minute, per user.
    llm_rate_limit_per_minute: int = 10

    # Uploaded documents are read in memory for their text and never stored.
    document_max_bytes: int = 5 * 1024 * 1024

    # The web app's public URL. OAuth callbacks return through its /api rewrite,
    # so the session cookie is first-party.
    public_web_url: str = "http://localhost:3000"
    # OAuth sign-in. A provider is offered only when both its values are set: create an
    # OAuth app at the provider with callback
    # <public_web_url>/api/v1/auth/oauth/<google|github>/callback.
    # Google OAuth client id.
    oauth_google_client_id: str | None = None
    # Google OAuth client secret.
    oauth_google_client_secret: SecretStr | None = None
    # GitHub OAuth app client id.
    oauth_github_client_id: str | None = None
    # GitHub OAuth app client secret.
    oauth_github_client_secret: SecretStr | None = None

    # Users' own provider API keys ("bring your own key") are stored encrypted with a
    # master key derived from this secret (at least 32 characters). Unset: users cannot
    # add keys. To rotate: raise the version, set the new secret, and list the old one
    # as "1:<old secret>" in credentials_previous_secrets (comma-separated).
    credentials_secret: SecretStr | None = None
    # Version of credentials_secret; stored with each key it encrypts.
    credentials_key_version: int = 1
    # Old secrets still able to decrypt: "1:<old secret>,2:<...>".
    credentials_previous_secrets: SecretStr | None = None

    # Send Strict-Transport-Security. Only when the API is reached over HTTPS only.
    hsts: bool = False

    # Shared rate-limit store. Required to run more than one API replica.
    redis_url: SecretStr | None = None

    # Requests per minute, per developer API key (Authorization: Bearer cmp_...).
    api_key_rate_limit_per_minute: int = 60
    # Most active developer keys a workspace may hold.
    api_keys_per_workspace: int = 25
    # How long developer API request records are kept.
    api_usage_retention_days: int = 90

    # Private beta. "invite": new accounts (password or Google/GitHub) need an invitation
    # an administrator created. "open": anyone can sign up.
    signup_mode: Literal["open", "invite"] = "open"
    # Counts (never text) recorded for each optimization, used to measure real savings.
    optimization_metrics_retention_days: int = 365
    # Errors recorded by the API and reported by browsers (admin "Errors" view).
    error_events_retention_days: int = 30
    # Browser error reports accepted per minute, per IP.
    client_error_rate_limit_per_minute: int = 20
    # Shown on the Support and Privacy pages when set.
    support_email: str | None = None

    # Sign-in and sign-up attempts allowed per window, per IP and per account.
    auth_rate_limit_attempts: int = 10
    # Length of that window.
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
        "support_email",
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
