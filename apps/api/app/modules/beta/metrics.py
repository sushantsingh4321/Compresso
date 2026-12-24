"""Measured savings (from counts recorded per optimization) and meaning accuracy."""

from __future__ import annotations

import statistics
from collections import Counter, defaultdict
from collections.abc import Callable, Iterable
from datetime import timedelta

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import Feedback, OptimizationEvent, OptimizationRun, Workspace
from app.models._mixins import utcnow
from app.modules.beta.schemas import (
    AccuracyOut,
    EvalCaseOut,
    EvalChangeOut,
    MeaningEvalOut,
    RuleFlagOut,
    SavedResultsOut,
    SavingsGroupOut,
    SavingsOut,
)
from app.modules.developer.keys import Principal
from app.modules.optimization.schemas import OptimizeOut
from app.modules.verification.evaluation import evaluate

#: Most recent runs used for percentiles; sums and counts cover the whole window.
MAX_ROWS = 100_000
#: Counts that are exact: from the model's own tokenizer, or reported by its provider.
EXACT = ("exact_local", "provider_reported")


def record_event(
    db: AsyncSession, workspace: Workspace, principal: Principal, chars: int, out: OptimizeOut
) -> None:
    """Add the counts of one optimization to the session. No text is stored."""
    rules = next((c for c in out.candidates if c.source == "rules"), None)
    selected = out.candidates[out.selected] if out.candidates else None
    db.add(
        OptimizationEvent(
            workspace_id=workspace.id,
            via="api" if principal.api_key else "web",
            mode=out.mode.value,
            level=out.level.value,
            model_id=out.model_id,
            tokenizer_id=out.tokenizer_id,
            count_kind=out.count_kind.value,
            characters=chars,
            original_tokens=out.original_tokens,
            rules_tokens=rules.token_count if rules else None,
            selected_tokens=selected.token_count if selected else None,
            selected_source=selected.source if selected else "rules",
            edits_total=len(rules.edits) if rules else 0,
            edits_default=sum(e.default_accepted for e in rules.edits) if rules else 0,
            verdict=selected.verification.verdict.value if selected else "passed",
            llm_status=out.llm.status,
            created_at=utcnow(),
        )
    )


def _pct(part: int, whole: int) -> float | None:
    return round(100 * part / whole, 1) if whole else None


def _group(key: str, rows: list[OptimizationEvent]) -> SavingsGroupOut:
    measured = [
        r
        for r in rows
        if r.count_kind in EXACT and r.original_tokens and r.selected_tokens is not None
    ]
    tokenizers = len({r.tokenizer_id for r in measured})
    one_unit = tokenizers == 1
    original = sum(r.original_tokens or 0 for r in measured)
    optimized = sum(r.selected_tokens or 0 for r in measured)
    per_run = sorted(
        100 * ((r.original_tokens or 0) - (r.selected_tokens or 0)) / (r.original_tokens or 1)
        for r in measured
    )

    def q(p: float) -> float | None:
        if not per_run:
            return None
        if len(per_run) == 1:
            return round(per_run[0], 1)
        return round(statistics.quantiles(per_run, n=100, method="inclusive")[int(p) - 1], 1)

    return SavingsGroupOut(
        key=key,
        runs=len(measured),
        tokenizers=tokenizers,
        original_tokens=original if one_unit else None,
        optimized_tokens=optimized if one_unit else None,
        saved_percent=_pct(original - optimized, original) if one_unit else None,
        median_percent=round(statistics.median(per_run), 1) if per_run else None,
        p25_percent=q(25),
        p75_percent=q(75),
        no_savings_share=round(sum(1 for p in per_run if p <= 0) / len(per_run), 3)
        if per_run
        else None,
    )


def _groups(
    rows: Iterable[OptimizationEvent], key: Callable[[OptimizationEvent], str]
) -> list[SavingsGroupOut]:
    by: dict[str, list[OptimizationEvent]] = defaultdict(list)
    for r in rows:
        by[key(r)].append(r)
    return [_group(k, v) for k, v in sorted(by.items())]


async def savings(db: AsyncSession, days: int) -> SavingsOut:
    since = utcnow() - timedelta(days=days)
    window = OptimizationEvent.created_at >= since
    total = int(
        await db.scalar(select(func.count()).select_from(OptimizationEvent).where(window)) or 0
    )
    rows = list(
        await db.scalars(
            select(OptimizationEvent)
            .where(window)
            .order_by(OptimizationEvent.created_at.desc())
            .limit(MAX_ROWS)
        )
    )
    saved = (
        await db.execute(
            select(OptimizationRun.original_tokens, OptimizationRun.optimized_tokens).where(
                OptimizationRun.created_at >= since,
                OptimizationRun.count_kind.in_(EXACT),
                OptimizationRun.original_tokens.is_not(None),
                OptimizationRun.optimized_tokens.is_not(None),
                OptimizationRun.original_tokens > 0,
            )
        )
    ).all()
    kept = [100 * (o - n) / o for o, n in saved if o and n is not None]
    return SavingsOut(
        days=days,
        since=since,
        runs=total,
        workspaces=len({r.workspace_id for r in rows}),
        via_web=sum(r.via == "web" for r in rows),
        via_api=sum(r.via == "api" for r in rows),
        exact_runs=sum(r.count_kind in EXACT and r.original_tokens is not None for r in rows),
        estimated_runs=sum(
            r.count_kind == "estimated" and r.original_tokens is not None for r in rows
        ),
        unmeasured_runs=sum(1 for r in rows if r.original_tokens is None),
        claude_used=sum(r.llm_status == "used" for r in rows),
        overall=_group("all", rows),
        by_level=_groups(rows, lambda r: r.level),
        by_mode=_groups(rows, lambda r: r.mode),
        by_tokenizer=_groups(rows, lambda r: r.tokenizer_id),
        saved_results=SavedResultsOut(
            results=len(kept),
            median_percent=round(statistics.median(kept), 1) if kept else None,
        ),
        truncated=total > len(rows),
    )


def meaning_eval() -> MeaningEvalOut:
    report = evaluate()
    return MeaningEvalOut(
        cases=len(report.results),
        changed=len(report.changed),
        caught=report.caught,
        same=len(report.same),
        false_alarms=report.false_alarms,
        by_change=[
            EvalChangeOut(change=k, caught=c, total=t) for k, (c, t) in report.by_change.items()
        ],
        wrong=[
            EvalCaseOut(
                id=r.id,
                original=r.original,
                rewrite=r.rewrite,
                label=r.label,
                change=r.change,
                verdict=r.verdict.value,
                issues=r.issues,
            )
            for r in report.results
            if not r.correct
        ],
        note=(
            "Hand-labelled pairs written by the developers, run through the same deterministic "
            "check the optimizer uses. They show which kinds of change the check can see; they "
            "are not a sample of real user texts."
        ),
    )


async def accuracy(db: AsyncSession, days: int) -> AccuracyOut:
    since = utcnow() - timedelta(days=days)
    rows = list(
        await db.execute(
            select(Feedback.meaning, Feedback.rule_ids).where(
                Feedback.kind == "result", Feedback.created_at >= since
            )
        )
    )
    flags: Counter[str] = Counter()
    for meaning, rule_ids in rows:
        if meaning == "changed":
            flags.update(rule_ids or [])
    return AccuracyOut(
        days=days,
        ratings=len(rows),
        kept=sum(1 for m, _ in rows if m == "kept"),
        changed=sum(1 for m, _ in rows if m == "changed"),
        flagged_rules=[RuleFlagOut(rule_id=k, flags=n) for k, n in flags.most_common(25)],
        evaluation=meaning_eval(),
    )
