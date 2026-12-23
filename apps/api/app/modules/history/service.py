from __future__ import annotations

import asyncio
import uuid
from collections import defaultdict

import regex
from sqlalchemy import delete, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.errors import NotFound
from app.models import OptimizationRun, User, Workspace
from app.models._mixins import as_utc
from app.modules.history.schemas import (
    HistorySummaryOut,
    ModelTotalsOut,
    RunListOut,
    RunOut,
    RunSummaryOut,
    SaveRunRequest,
)
from app.modules.optimization.service import Meter
from app.modules.pricing.service import input_cost
from app.modules.projects.service import get_project
from app.modules.tokenization.base import CountKind, TokenizerFailed, TokenizerUnavailable
from app.modules.tokenization.registry import MODELS, TOKENIZERS, TokenizerRegistry
from app.modules.tokenization.service import UnknownModel
from app.modules.verification.check import compare

TITLE_CHARS = 80


def title_for(text: str) -> str:
    first = regex.sub(r"\s+", " ", text).strip()
    return first if len(first) <= TITLE_CHARS else first[: TITLE_CHARS - 1].rstrip() + "…"


def _saved_cost(run: OptimizationRun) -> float | None:
    before = input_cost(run.model_id, run.original_tokens)
    after = input_cost(run.model_id, run.optimized_tokens)
    return None if before is None or after is None else before - after


def summary_out(run: OptimizationRun) -> RunSummaryOut:
    return RunSummaryOut(
        id=run.id,
        created_at=as_utc(run.created_at),
        title=run.title,
        mode=run.mode,
        level=run.level,
        source=run.source,
        model_id=run.model_id,
        tokenizer_id=run.tokenizer_id,
        count_kind=run.count_kind,
        original_tokens=run.original_tokens,
        optimized_tokens=run.optimized_tokens,
        edits_total=run.edits_total,
        edits_accepted=run.edits_accepted,
        verdict=run.verdict,
        project_id=run.project_id,
        input_cost_saved=_saved_cost(run),
    )


def run_out(run: OptimizationRun) -> RunOut:
    return RunOut(
        **summary_out(run).model_dump(),
        original_text=run.original_text,
        optimized_text=run.optimized_text,
    )


async def save(
    db: AsyncSession,
    registry: TokenizerRegistry,
    user: User,
    workspace: Workspace,
    body: SaveRunRequest,
) -> RunOut:
    if body.project_id is not None:
        await get_project(db, workspace, body.project_id)
    model = MODELS.get(body.model)
    if model is None:
        raise UnknownModel(f"Unknown model: {body.model}", details={"models": [body.model]})
    spec = TOKENIZERS[model.tokenizer_id]
    meter = Meter(registry.adapter(model), local=spec.count_kind is CountKind.EXACT_LOCAL)
    try:
        original_tokens: int | None = await meter.count(body.original)
        optimized_tokens: int | None = await meter.count(body.optimized)
    except (TokenizerUnavailable, TokenizerFailed):
        original_tokens = optimized_tokens = None
    verification = await asyncio.to_thread(compare, body.original, body.optimized)

    run = OptimizationRun(
        workspace_id=workspace.id,
        user_id=user.id,
        title=title_for(body.original),
        mode=body.mode.value,
        level=body.level.value,
        source=body.source,
        model_id=model.id,
        tokenizer_id=spec.id,
        count_kind=spec.count_kind.value,
        original_text=body.original,
        optimized_text=body.optimized,
        original_tokens=original_tokens,
        optimized_tokens=optimized_tokens,
        edits_total=body.edits_total,
        edits_accepted=min(body.edits_accepted, body.edits_total),
        verdict=verification.verdict.value,
        project_id=body.project_id,
    )
    db.add(run)
    await db.commit()
    await db.refresh(run)
    return run_out(run)


async def list_runs(
    db: AsyncSession,
    workspace: Workspace,
    limit: int,
    offset: int,
    project_id: uuid.UUID | None = None,
) -> RunListOut:
    where = OptimizationRun.workspace_id == workspace.id
    if project_id is not None:
        await get_project(db, workspace, project_id)
        where = where & (OptimizationRun.project_id == project_id)
    total = await db.scalar(select(func.count()).select_from(OptimizationRun).where(where))
    rows = await db.scalars(
        select(OptimizationRun)
        .where(where)
        .order_by(OptimizationRun.created_at.desc(), OptimizationRun.id)
        .limit(limit)
        .offset(offset)
    )
    return RunListOut(items=[summary_out(r) for r in rows], total=total or 0)


async def get_run(db: AsyncSession, workspace: Workspace, run_id: uuid.UUID) -> OptimizationRun:
    run = await db.get(OptimizationRun, run_id)
    # Another workspace's run is reported as missing, not forbidden, so ids reveal nothing.
    if run is None or run.workspace_id != workspace.id:
        raise NotFound("This saved result does not exist.")
    return run


async def assign(
    db: AsyncSession, workspace: Workspace, run_id: uuid.UUID, project_id: uuid.UUID | None
) -> RunOut:
    run = await get_run(db, workspace, run_id)
    if project_id is not None:
        await get_project(db, workspace, project_id)
    run.project_id = project_id
    await db.commit()
    await db.refresh(run)
    return run_out(run)


async def delete_run(db: AsyncSession, workspace: Workspace, run_id: uuid.UUID) -> None:
    run = await get_run(db, workspace, run_id)
    await db.delete(run)
    await db.commit()


async def delete_all(db: AsyncSession, workspace: Workspace) -> int:
    result = await db.execute(
        delete(OptimizationRun).where(OptimizationRun.workspace_id == workspace.id)
    )
    await db.commit()
    return int(getattr(result, "rowcount", 0) or 0)


async def summary(db: AsyncSession, workspace: Workspace) -> HistorySummaryOut:
    runs = list(
        await db.scalars(
            select(OptimizationRun).where(OptimizationRun.workspace_id == workspace.id)
        )
    )
    reductions: list[float] = []
    cost_saved = 0.0
    without_price = 0
    groups: dict[str, list[OptimizationRun]] = defaultdict(list)
    for run in runs:
        groups[run.model_id].append(run)
        if run.original_tokens and run.optimized_tokens is not None:
            reductions.append((run.original_tokens - run.optimized_tokens) / run.original_tokens)
        saved = _saved_cost(run)
        if saved is None:
            without_price += 1
        else:
            cost_saved += saved

    by_model: list[ModelTotalsOut] = []
    for model_id, group in groups.items():
        measured = [
            r for r in group if r.original_tokens is not None and r.optimized_tokens is not None
        ]
        original = sum(r.original_tokens or 0 for r in measured)
        optimized = sum(r.optimized_tokens or 0 for r in measured)
        costs = [_saved_cost(r) for r in group]
        priced = [c for c in costs if c is not None]
        by_model.append(
            ModelTotalsOut(
                model_id=model_id,
                tokenizer_id=group[0].tokenizer_id,
                count_kind=group[0].count_kind,
                runs=len(group),
                original_tokens=original,
                optimized_tokens=optimized,
                tokens_saved=original - optimized,
                input_cost_saved=sum(priced) if priced else None,
            )
        )
    by_model.sort(key=lambda m: (-m.runs, m.model_id))

    return HistorySummaryOut(
        runs=len(runs),
        measured_runs=len(reductions),
        average_reduction_pct=(sum(reductions) / len(reductions) * 100) if reductions else None,
        input_cost_saved=cost_saved,
        runs_without_price=without_price,
        by_model=by_model,
        last_run_at=max((as_utc(r.created_at) for r in runs), default=None),
    )
