from __future__ import annotations

import uuid

from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.errors import Conflict, NotFound
from app.models import OptimizationRun, Project, Workspace
from app.models._mixins import as_utc
from app.modules.projects.schemas import ProjectIn, ProjectListOut, ProjectOut, ProjectUpdate

MAX_PROJECTS = 200


def project_out(project: Project, runs: int) -> ProjectOut:
    return ProjectOut(
        id=project.id,
        name=project.name,
        description=project.description,
        created_at=as_utc(project.created_at),
        updated_at=as_utc(project.updated_at),
        runs=runs,
    )


async def _run_count(db: AsyncSession, project_id: uuid.UUID) -> int:
    n = await db.scalar(
        select(func.count())
        .select_from(OptimizationRun)
        .where(OptimizationRun.project_id == project_id)
    )
    return int(n or 0)


async def get_project(db: AsyncSession, workspace: Workspace, project_id: uuid.UUID) -> Project:
    project = await db.get(Project, project_id)
    if project is None or project.workspace_id != workspace.id:
        raise NotFound("This project does not exist.")
    return project


async def list_projects(db: AsyncSession, workspace: Workspace) -> ProjectListOut:
    counts = (
        select(OptimizationRun.project_id, func.count().label("n"))
        .where(OptimizationRun.workspace_id == workspace.id)
        .group_by(OptimizationRun.project_id)
        .subquery()
    )
    rows = await db.execute(
        select(Project, func.coalesce(counts.c.n, 0))
        .outerjoin(counts, counts.c.project_id == Project.id)
        .where(Project.workspace_id == workspace.id)
        .order_by(Project.name)
    )
    return ProjectListOut(items=[project_out(p, int(n)) for p, n in rows.all()])


async def _commit_unique(db: AsyncSession, name: str) -> None:
    try:
        await db.commit()
    except IntegrityError as exc:
        await db.rollback()
        raise Conflict(f"A project named “{name}” already exists.", code="project_exists") from exc


async def create(db: AsyncSession, workspace: Workspace, body: ProjectIn) -> ProjectOut:
    total = await db.scalar(
        select(func.count()).select_from(Project).where(Project.workspace_id == workspace.id)
    )
    if (total or 0) >= MAX_PROJECTS:
        raise Conflict(
            f"A workspace can have at most {MAX_PROJECTS} projects.", code="too_many_projects"
        )
    project = Project(workspace_id=workspace.id, name=body.name, description=body.description)
    db.add(project)
    await _commit_unique(db, body.name)
    await db.refresh(project)
    return project_out(project, 0)


async def update(
    db: AsyncSession, workspace: Workspace, project_id: uuid.UUID, body: ProjectUpdate
) -> ProjectOut:
    project = await get_project(db, workspace, project_id)
    if body.name is not None:
        project.name = body.name
    if body.description is not None:
        project.description = body.description
    await _commit_unique(db, project.name)
    await db.refresh(project)
    return project_out(project, await _run_count(db, project.id))


async def delete(db: AsyncSession, workspace: Workspace, project_id: uuid.UUID) -> None:
    """Delete a project. Its saved results stay in history, ungrouped."""
    project = await get_project(db, workspace, project_id)
    runs = await db.scalars(select(OptimizationRun).where(OptimizationRun.project_id == project.id))
    for run in runs:  # explicit, so SQLite without FK enforcement behaves like Postgres
        run.project_id = None
    await db.delete(project)
    await db.commit()
