from __future__ import annotations

import uuid

from fastapi import APIRouter, Response

from app.api.deps import DbSession
from app.core.errors import ErrorResponse
from app.modules.auth.deps import CurrentUser
from app.modules.auth.service import personal_workspace
from app.modules.projects import service
from app.modules.projects.schemas import ProjectIn, ProjectListOut, ProjectOut, ProjectUpdate

router = APIRouter(prefix="/projects", tags=["projects"])

ERRORS: dict[int | str, dict[str, object]] = {
    401: {"model": ErrorResponse},
    404: {"model": ErrorResponse},
    409: {"model": ErrorResponse},
    422: {"model": ErrorResponse},
}


@router.get("", response_model=ProjectListOut, responses=ERRORS)
async def list_projects(user: CurrentUser, db: DbSession) -> ProjectListOut:
    """Projects in the personal workspace, by name, with how many saved results each holds."""
    return await service.list_projects(db, await personal_workspace(db, user))


@router.post("", response_model=ProjectOut, status_code=201, responses=ERRORS)
async def create_project(body: ProjectIn, user: CurrentUser, db: DbSession) -> ProjectOut:
    return await service.create(db, await personal_workspace(db, user), body)


@router.get("/{project_id}", response_model=ProjectOut, responses=ERRORS)
async def get_project(project_id: uuid.UUID, user: CurrentUser, db: DbSession) -> ProjectOut:
    workspace = await personal_workspace(db, user)
    project = await service.get_project(db, workspace, project_id)
    return service.project_out(project, await service._run_count(db, project.id))


@router.patch("/{project_id}", response_model=ProjectOut, responses=ERRORS)
async def update_project(
    project_id: uuid.UUID, body: ProjectUpdate, user: CurrentUser, db: DbSession
) -> ProjectOut:
    return await service.update(db, await personal_workspace(db, user), project_id, body)


@router.delete("/{project_id}", status_code=204, responses=ERRORS)
async def delete_project(project_id: uuid.UUID, user: CurrentUser, db: DbSession) -> Response:
    """Delete a project. Its saved results are kept and become ungrouped."""
    await service.delete(db, await personal_workspace(db, user), project_id)
    return Response(status_code=204)
