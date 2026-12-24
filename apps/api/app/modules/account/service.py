"""Privacy controls: retention, export and account deletion."""

from __future__ import annotations

from datetime import timedelta
from typing import Any

from sqlalchemy import delete, func, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.errors import AppError, NotAuthenticated
from app.core.security import verify_password
from app.models import (
    ApiKey,
    ApiUsage,
    AuditEvent,
    ErrorEvent,
    Feedback,
    Invite,
    OAuthAccount,
    OptimizationEvent,
    OptimizationRun,
    Project,
    ProviderCredential,
    UsageCounter,
    User,
    UserSession,
    Workspace,
)
from app.models._mixins import as_utc, utcnow
from app.modules.account.schemas import DeleteAccountRequest, PrivacySettingsOut
from app.modules.auth.service import normalise_email

EXPORT_FORMAT = "compresso-export/1"


class ConfirmationMismatch(AppError):
    status_code = 422
    code = "confirmation_mismatch"


async def purge_expired(db: AsyncSession, workspace: Workspace) -> int:
    """Delete saved results older than the workspace's retention period."""
    days = workspace.history_retention_days
    if not days:
        return 0
    cutoff = utcnow() - timedelta(days=days)
    result = await db.execute(
        delete(OptimizationRun).where(
            OptimizationRun.workspace_id == workspace.id, OptimizationRun.created_at < cutoff
        )
    )
    await db.commit()
    return int(getattr(result, "rowcount", 0) or 0)


async def settings_out(db: AsyncSession, user: User, workspace: Workspace) -> PrivacySettingsOut:
    runs = await db.scalar(
        select(func.count())
        .select_from(OptimizationRun)
        .where(OptimizationRun.workspace_id == workspace.id)
    )
    projects = await db.scalar(
        select(func.count()).select_from(Project).where(Project.workspace_id == workspace.id)
    )
    return PrivacySettingsOut(
        history_retention_days=workspace.history_retention_days,
        saved_runs=int(runs or 0),
        projects=int(projects or 0),
        has_password=user.password_hash is not None,
    )


async def set_retention(db: AsyncSession, workspace: Workspace, days: int | None) -> None:
    workspace.history_retention_days = days
    await db.commit()
    await purge_expired(db, workspace)


def _iso(value: Any) -> str | None:
    return as_utc(value).isoformat() if value is not None else None


async def export(db: AsyncSession, user: User) -> dict[str, Any]:
    """Everything stored about the user, as plain JSON. Secrets (password and
    session hashes) are left out; they are not personal data you can use."""
    workspaces = list(await db.scalars(select(Workspace).where(Workspace.owner_user_id == user.id)))
    ids = [w.id for w in workspaces]
    projects = list(
        await db.scalars(
            select(Project).where(Project.workspace_id.in_(ids)).order_by(Project.created_at)
        )
    )
    runs = list(
        await db.scalars(
            select(OptimizationRun)
            .where(OptimizationRun.workspace_id.in_(ids))
            .order_by(OptimizationRun.created_at)
        )
    )
    sessions = list(await db.scalars(select(UserSession).where(UserSession.user_id == user.id)))
    errors = list(
        await db.scalars(
            select(ErrorEvent).where(ErrorEvent.user_id == user.id).order_by(ErrorEvent.created_at)
        )
    )
    feedback = list(
        await db.scalars(
            select(Feedback).where(Feedback.user_id == user.id).order_by(Feedback.created_at)
        )
    )
    events = list(
        await db.scalars(
            select(OptimizationEvent)
            .where(OptimizationEvent.workspace_id.in_(ids))
            .order_by(OptimizationEvent.created_at)
        )
    )
    oauth = list(await db.scalars(select(OAuthAccount).where(OAuthAccount.user_id == user.id)))
    counters = list(
        await db.scalars(
            select(UsageCounter)
            .where(UsageCounter.workspace_id.in_(ids))
            .order_by(UsageCounter.period, UsageCounter.metric)
        )
    )
    api_keys = list(await db.scalars(select(ApiKey).where(ApiKey.workspace_id.in_(ids))))
    credentials = list(
        await db.scalars(select(ProviderCredential).where(ProviderCredential.workspace_id.in_(ids)))
    )
    usage_rows = int(
        await db.scalar(
            select(func.count()).select_from(ApiUsage).where(ApiUsage.workspace_id.in_(ids))
        )
        or 0
    )
    return {
        "format": EXPORT_FORMAT,
        "exported_at": utcnow().isoformat(),
        "user": {
            "id": str(user.id),
            "email": user.email,
            "display_name": user.display_name,
            "avatar_url": user.avatar_url,
            "email_verified": user.email_verified,
            "has_password": user.password_hash is not None,
            "created_at": _iso(user.created_at),
        },
        "sign_in_methods": [
            {"provider": o.provider, "linked_at": _iso(o.created_at)} for o in oauth
        ],
        "sessions": [
            {
                "created_at": _iso(s.created_at),
                "last_seen_at": _iso(s.last_seen_at),
                "expires_at": _iso(s.expires_at),
                "revoked_at": _iso(s.revoked_at),
            }
            for s in sessions
        ],
        "workspaces": [
            {
                "id": str(w.id),
                "name": w.name,
                "type": str(w.workspace_type),
                "plan": w.plan,
                "history_retention_days": w.history_retention_days,
                "created_at": _iso(w.created_at),
            }
            for w in workspaces
        ],
        "projects": [
            {
                "id": str(p.id),
                "workspace_id": str(p.workspace_id),
                "name": p.name,
                "description": p.description,
                "created_at": _iso(p.created_at),
            }
            for p in projects
        ],
        "api_keys": [
            {
                "id": str(k.id),
                "name": k.name,
                "prefix": k.prefix,
                "created_at": _iso(k.created_at),
                "expires_at": _iso(k.expires_at),
                "last_used_at": _iso(k.last_used_at),
                "revoked_at": _iso(k.revoked_at),
            }
            for k in api_keys
        ],
        #: Your own provider keys: which provider and the last four characters. The keys
        #: themselves are never exported.
        "provider_keys": [
            {
                "provider": c.provider,
                "hint": c.hint,
                "created_at": _iso(c.created_at),
                "updated_at": _iso(c.updated_at),
            }
            for c in credentials
        ],
        "feedback": [
            {
                "id": str(f.id),
                "kind": f.kind,
                "message": f.message,
                "page": f.page,
                "meaning": f.meaning,
                "rule_ids": list(f.rule_ids or []),
                "mode": f.mode,
                "level": f.level,
                "model_id": f.model_id,
                "original_text": f.original_text,
                "optimized_text": f.optimized_text,
                "status": f.status,
                "created_at": _iso(f.created_at),
            }
            for f in feedback
        ],
        #: Errors you ran into, as recorded for the operators (no request content).
        "errors": [
            {
                "created_at": _iso(e.created_at),
                "source": e.source,
                "kind": e.kind,
                "message": e.message,
                "route": e.route,
                "request_id": e.request_id,
            }
            for e in errors
        ],
        #: Counts recorded for each optimization (no text), used to measure savings.
        "optimization_measurements": [
            {
                "created_at": _iso(e.created_at),
                "via": e.via,
                "mode": e.mode,
                "level": e.level,
                "model_id": e.model_id,
                "tokenizer_id": e.tokenizer_id,
                "count_kind": e.count_kind,
                "characters": e.characters,
                "original_tokens": e.original_tokens,
                "rules_tokens": e.rules_tokens,
                "selected_tokens": e.selected_tokens,
                "selected_source": e.selected_source,
                "edits_total": e.edits_total,
                "edits_default": e.edits_default,
                "verdict": e.verdict,
                "llm_status": e.llm_status,
            }
            for e in events
        ],
        #: Usage rows hold method, route, status, duration and size only; see /developer/usage.
        "api_usage_records": usage_rows,
        "monthly_usage": [
            {
                "workspace_id": str(c.workspace_id),
                "period": c.period,
                "metric": c.metric,
                "count": c.count,
            }
            for c in counters
        ],
        "saved_results": [
            {
                "id": str(r.id),
                "workspace_id": str(r.workspace_id),
                "project_id": str(r.project_id) if r.project_id else None,
                "created_at": _iso(r.created_at),
                "title": r.title,
                "mode": r.mode,
                "level": r.level,
                "source": r.source,
                "model_id": r.model_id,
                "tokenizer_id": r.tokenizer_id,
                "count_kind": r.count_kind,
                "original_tokens": r.original_tokens,
                "optimized_tokens": r.optimized_tokens,
                "edits_total": r.edits_total,
                "edits_accepted": r.edits_accepted,
                "verdict": r.verdict,
                "original_text": r.original_text,
                "optimized_text": r.optimized_text,
            }
            for r in runs
        ],
    }


async def delete_account(db: AsyncSession, user: User, body: DeleteAccountRequest) -> None:
    """Permanently delete the user and everything they own. Rows are deleted
    explicitly, child tables first, so the result does not depend on the
    database enforcing ON DELETE CASCADE."""
    if normalise_email(body.confirm_email) != user.email:
        raise ConfirmationMismatch("Type your account's email address to confirm.")
    if user.password_hash is not None and not verify_password(
        user.password_hash, body.password or ""
    ):
        raise NotAuthenticated("Incorrect password.", code="invalid_credentials")

    ids = list(await db.scalars(select(Workspace.id).where(Workspace.owner_user_id == user.id)))
    await db.execute(delete(OptimizationRun).where(OptimizationRun.workspace_id.in_(ids)))
    await db.execute(delete(OptimizationRun).where(OptimizationRun.user_id == user.id))
    await db.execute(delete(ApiUsage).where(ApiUsage.workspace_id.in_(ids)))
    await db.execute(delete(ApiKey).where(ApiKey.workspace_id.in_(ids)))
    await db.execute(delete(ProviderCredential).where(ProviderCredential.workspace_id.in_(ids)))
    await db.execute(delete(ApiKey).where(ApiKey.created_by == user.id))
    await db.execute(delete(UsageCounter).where(UsageCounter.workspace_id.in_(ids)))
    await db.execute(delete(OptimizationEvent).where(OptimizationEvent.workspace_id.in_(ids)))
    await db.execute(delete(Feedback).where(Feedback.user_id == user.id))
    await db.execute(update(Invite).where(Invite.created_by == user.id).values(created_by=None))
    await db.execute(update(ErrorEvent).where(ErrorEvent.user_id == user.id).values(user_id=None))
    await db.execute(
        update(AuditEvent).where(AuditEvent.actor_user_id == user.id).values(actor_user_id=None)
    )
    await db.execute(delete(Project).where(Project.workspace_id.in_(ids)))
    await db.execute(delete(Workspace).where(Workspace.id.in_(ids)))
    await db.execute(delete(UserSession).where(UserSession.user_id == user.id))
    await db.execute(delete(OAuthAccount).where(OAuthAccount.user_id == user.id))
    await db.execute(delete(User).where(User.id == user.id))
    await db.commit()
