from __future__ import annotations

import uuid
from typing import Annotated

from fastapi import APIRouter, Query, Request, Response

from app.api.deps import DbSession, SettingsDep
from app.core.errors import ErrorResponse, PayloadTooLarge, RateLimited
from app.core.rate_limit import RateLimiter
from app.modules.account.service import purge_expired
from app.modules.auth.deps import CurrentUser
from app.modules.auth.service import personal_workspace
from app.modules.credentials.resolve import providers_for
from app.modules.history import service
from app.modules.history.schemas import (
    AssignProjectRequest,
    HistorySummaryOut,
    RunListOut,
    RunOut,
    SaveRunRequest,
)

router = APIRouter(prefix="/history", tags=["history"])

ERRORS: dict[int | str, dict[str, object]] = {
    401: {"model": ErrorResponse},
    404: {"model": ErrorResponse},
    422: {"model": ErrorResponse},
}


@router.post(
    "",
    response_model=RunOut,
    status_code=201,
    responses={**ERRORS, 413: {"model": ErrorResponse}, 429: {"model": ErrorResponse}},
)
async def save_run(
    body: SaveRunRequest,
    request: Request,
    user: CurrentUser,
    db: DbSession,
    settings: SettingsDep,
) -> RunOut:
    """Save an optimization result. The server recounts tokens and re-runs the checks."""
    if max(len(body.original), len(body.optimized)) > settings.analyze_max_chars:
        raise PayloadTooLarge(
            f"Text is longer than {settings.analyze_max_chars:,} characters.",
            details={"max_chars": settings.analyze_max_chars},
        )
    limiter: RateLimiter = request.app.state.optimize_limiter
    if not await limiter.hit(f"history:{user.id}"):
        raise RateLimited("Too many requests. Wait a moment and try again.")
    workspace = await personal_workspace(db, user)
    providers = await providers_for(request, db, workspace)
    return await service.save(db, providers.registry, user, workspace, body)


@router.get("", response_model=RunListOut, responses=ERRORS)
async def list_runs(
    user: CurrentUser,
    db: DbSession,
    limit: Annotated[int, Query(ge=1, le=100)] = 25,
    offset: Annotated[int, Query(ge=0)] = 0,
    project_id: uuid.UUID | None = None,
) -> RunListOut:
    """Saved results in the personal workspace, newest first, without the full texts.

    Pass project_id to list only the results in that project.
    """
    workspace = await personal_workspace(db, user)
    await purge_expired(db, workspace)
    return await service.list_runs(db, workspace, limit, offset, project_id)


@router.get("/summary", response_model=HistorySummaryOut, responses=ERRORS)
async def history_summary(user: CurrentUser, db: DbSession) -> HistorySummaryOut:
    """Totals across saved results: per model token totals, average reduction, cost saved."""
    workspace = await personal_workspace(db, user)
    await purge_expired(db, workspace)
    return await service.summary(db, workspace)


@router.get("/{run_id}", response_model=RunOut, responses=ERRORS)
async def get_run(run_id: uuid.UUID, user: CurrentUser, db: DbSession) -> RunOut:
    workspace = await personal_workspace(db, user)
    await purge_expired(db, workspace)
    return service.run_out(await service.get_run(db, workspace, run_id))


@router.put("/{run_id}/project", response_model=RunOut, responses=ERRORS)
async def assign_project(
    run_id: uuid.UUID, body: AssignProjectRequest, user: CurrentUser, db: DbSession
) -> RunOut:
    """Move a saved result into a project, or out of one with project_id null."""
    workspace = await personal_workspace(db, user)
    return await service.assign(db, workspace, run_id, body.project_id)


@router.delete("/{run_id}", status_code=204, responses=ERRORS)
async def delete_run(run_id: uuid.UUID, user: CurrentUser, db: DbSession) -> Response:
    workspace = await personal_workspace(db, user)
    await service.delete_run(db, workspace, run_id)
    return Response(status_code=204)


@router.delete("", status_code=204, responses=ERRORS)
async def delete_all(user: CurrentUser, db: DbSession) -> Response:
    """Delete every saved result in the personal workspace."""
    workspace = await personal_workspace(db, user)
    await service.delete_all(db, workspace)
    return Response(status_code=204)
