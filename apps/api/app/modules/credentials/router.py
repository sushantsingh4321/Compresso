from __future__ import annotations

from fastapi import APIRouter, Request, Response

from app.api.deps import DbSession
from app.core.errors import ErrorResponse
from app.modules.auth.deps import CurrentUser
from app.modules.auth.service import personal_workspace
from app.modules.credentials import service
from app.modules.credentials.schemas import (
    CredentialOut,
    CredentialsOut,
    ProviderName,
    SetCredentialRequest,
)

# Browser session only (CurrentUser): an API key cannot read or change provider keys.
router = APIRouter(prefix="/credentials", tags=["credentials"])

ERRORS: dict[int | str, dict[str, object]] = {
    401: {"model": ErrorResponse},
    404: {"model": ErrorResponse},
    422: {"model": ErrorResponse},
    502: {"model": ErrorResponse},
    503: {"model": ErrorResponse},
}


@router.get("", response_model=CredentialsOut, responses=ERRORS)
async def list_credentials(request: Request, user: CurrentUser, db: DbSession) -> CredentialsOut:
    """Provider keys saved for your workspace. Keys are never returned, only their last
    four characters."""
    workspace = await personal_workspace(db, user)
    return await service.list_credentials(db, workspace, request.app.state.credential_cipher)


@router.put("/{provider}", response_model=CredentialOut, responses=ERRORS)
async def set_credential(
    provider: ProviderName,
    body: SetCredentialRequest,
    request: Request,
    user: CurrentUser,
    db: DbSession,
) -> CredentialOut:
    """Add or replace your key for a provider.

    The key is checked with the provider (a free request that lists one model), then
    stored encrypted. Requests that need this provider then use your key, and your
    provider bills you for them.
    """
    workspace = await personal_workspace(db, user)
    return await service.set_credential(
        db,
        user,
        workspace,
        provider,
        body.api_key,
        request.app.state.credential_cipher,
        request.app.state.anthropic_http_client,
    )


@router.delete("/{provider}", status_code=204, responses=ERRORS)
async def delete_credential(provider: ProviderName, user: CurrentUser, db: DbSession) -> Response:
    """Delete your key for a provider. The server's own key, if any, is used again."""
    workspace = await personal_workspace(db, user)
    await service.delete_credential(db, user, workspace, provider)
    return Response(status_code=204)
