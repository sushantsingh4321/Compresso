"""Store, check and load a workspace's own provider API keys."""

from __future__ import annotations

import anthropic
import httpx2
import structlog
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.crypto import (
    CredentialCipher,
    CredentialsUnavailable,
    DecryptionFailed,
    Sealed,
)
from app.core.errors import AppError
from app.models import ProviderCredential, User, Workspace
from app.modules.admin.service import record
from app.modules.credentials.schemas import CredentialOut, CredentialsOut, ProviderName

log = structlog.get_logger(__name__)

USED_FOR: dict[ProviderName, list[str]] = {
    ProviderName.ANTHROPIC: [
        "Claude rewrites and meaning reviews in Optimize",
        "Exact Claude token counts in Analyze, Compare and Optimize",
    ],
}
KEY_PREFIX = {ProviderName.ANTHROPIC: "sk-ant-"}


class CredentialsDisabled(AppError):
    status_code = 503
    code = "credentials_not_configured"


class InvalidProviderKey(AppError):
    status_code = 422
    code = "invalid_provider_key"


class ProviderUnreachable(AppError):
    status_code = 502
    code = "provider_unreachable"


class CredentialNotFound(AppError):
    status_code = 404
    code = "credential_not_found"


def context(workspace_id: object, provider: ProviderName) -> str:
    return f"workspace:{workspace_id}:provider:{provider.value}"


def _require(cipher: CredentialCipher | None) -> CredentialCipher:
    if cipher is None:
        raise CredentialsDisabled(
            "This server is not set up to store provider keys (COMPRESSO_CREDENTIALS_SECRET)."
        )
    return cipher


async def check_anthropic_key(api_key: str, http_client: httpx2.AsyncClient | None) -> None:
    """Confirm Anthropic accepts the key, with a free request (list one model)."""
    client = anthropic.AsyncAnthropic(
        api_key=api_key, max_retries=1, timeout=15.0, http_client=http_client
    )
    try:
        await client.models.list(limit=1)
    except (anthropic.AuthenticationError, anthropic.PermissionDeniedError) as exc:
        raise InvalidProviderKey("Anthropic rejected this API key.") from exc
    except (anthropic.APIConnectionError, anthropic.APIStatusError) as exc:
        raise ProviderUnreachable(
            "Could not confirm the key with Anthropic. Try again in a moment."
        ) from exc
    finally:
        if http_client is None:
            await client.close()


async def _row(
    db: AsyncSession, workspace: Workspace, provider: ProviderName
) -> ProviderCredential | None:
    return await db.scalar(
        select(ProviderCredential).where(
            ProviderCredential.workspace_id == workspace.id,
            ProviderCredential.provider == provider.value,
        )
    )


def _sealed(row: ProviderCredential) -> Sealed:
    return Sealed(row.key_version, row.wrapped_key, row.nonce, row.ciphertext)


def _readable(cipher: CredentialCipher | None, row: ProviderCredential) -> bool:
    if cipher is None:
        return False
    try:
        cipher.open(_sealed(row), context(row.workspace_id, ProviderName(row.provider)))
    except (CredentialsUnavailable, DecryptionFailed):
        return False
    return True


def _out(
    provider: ProviderName, row: ProviderCredential | None, cipher: CredentialCipher | None
) -> CredentialOut:
    if row is None:
        return CredentialOut(
            provider=provider,
            status="none",
            hint=None,
            created_at=None,
            updated_at=None,
            used_for=USED_FOR[provider],
        )
    return CredentialOut(
        provider=provider,
        status="active" if _readable(cipher, row) else "unreadable",
        hint=row.hint,
        created_at=row.created_at,
        updated_at=row.updated_at,
        used_for=USED_FOR[provider],
    )


async def list_credentials(
    db: AsyncSession, workspace: Workspace, cipher: CredentialCipher | None
) -> CredentialsOut:
    items = [_out(p, await _row(db, workspace, p), cipher) for p in ProviderName]
    return CredentialsOut(enabled=cipher is not None, items=items)


async def set_credential(
    db: AsyncSession,
    user: User,
    workspace: Workspace,
    provider: ProviderName,
    api_key: str,
    cipher: CredentialCipher | None,
    http_client: httpx2.AsyncClient | None,
) -> CredentialOut:
    cipher = _require(cipher)
    if not api_key.startswith(KEY_PREFIX[provider]) or any(c.isspace() for c in api_key):
        raise InvalidProviderKey(
            f"This does not look like an Anthropic API key (they start with "
            f"“{KEY_PREFIX[provider]}”)."
        )
    await check_anthropic_key(api_key, http_client)
    sealed = cipher.seal(api_key, context(workspace.id, provider))
    row = await _row(db, workspace, provider)
    replaced = row is not None
    if row is None:
        row = ProviderCredential(workspace_id=workspace.id, provider=provider.value)
        db.add(row)
    row.created_by = user.id
    row.key_version = sealed.key_version
    row.wrapped_key = sealed.wrapped_key
    row.nonce = sealed.nonce
    row.ciphertext = sealed.ciphertext
    row.hint = api_key[-4:]
    record(
        db,
        user,
        "credential.replace" if replaced else "credential.add",
        "workspace",
        str(workspace.id),
        {"provider": provider.value, "hint": row.hint},
    )
    await db.commit()
    await db.refresh(row)
    log.info("credential_saved", provider=provider.value, workspace_id=str(workspace.id))
    return _out(provider, row, cipher)


async def delete_credential(
    db: AsyncSession, user: User, workspace: Workspace, provider: ProviderName
) -> None:
    row = await _row(db, workspace, provider)
    if row is None:
        raise CredentialNotFound("No key is saved for this provider.")
    await db.delete(row)
    record(
        db,
        user,
        "credential.delete",
        "workspace",
        str(workspace.id),
        {"provider": provider.value, "hint": row.hint},
    )
    await db.commit()


async def load_key(
    db: AsyncSession,
    workspace: Workspace,
    provider: ProviderName,
    cipher: CredentialCipher | None,
) -> tuple[str, str] | None:
    """The workspace's decrypted key and a cache tag for it, or None.

    A key that can no longer be decrypted is treated as absent (and logged); Settings
    shows it as unreadable so the user can add it again.
    """
    if cipher is None:
        return None
    row = await _row(db, workspace, provider)
    if row is None:
        return None
    try:
        key = cipher.open(_sealed(row), context(workspace.id, provider))
    except (CredentialsUnavailable, DecryptionFailed):
        log.warning("credential_unreadable", provider=provider.value, credential_id=str(row.id))
        return None
    return key, f"{row.id}:{row.updated_at.isoformat()}"
