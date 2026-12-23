"""Server administration. Admins see account metadata and counts, never saved texts."""

from __future__ import annotations

import json
import uuid
from datetime import timedelta
from typing import Any

from sqlalchemy import func, or_, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.errors import Conflict, NotFound
from app.models import (
    ApiKey,
    AuditEvent,
    OptimizationRun,
    UsageCounter,
    User,
    UserSession,
    UserStatus,
    Workspace,
    WorkspaceType,
)
from app.models._mixins import as_utc, utcnow
from app.modules.admin.schemas import (
    AdminOverviewOut,
    AdminUserListOut,
    AdminUserOut,
    AdminUserUpdate,
    AuditEventOut,
    AuditListOut,
)
from app.modules.plans.metering import period_of
from app.modules.plans.plans import PLANS
from app.modules.plans.router import plan_out


class UnknownPlan(Conflict):
    status_code = 422
    code = "unknown_plan"


def record(
    db: AsyncSession,
    actor: User | None,
    action: str,
    target_type: str,
    target_id: str,
    details: dict[str, Any],
) -> None:
    db.add(
        AuditEvent(
            actor_user_id=actor.id if actor else None,
            action=action,
            target_type=target_type,
            target_id=target_id,
            details=json.dumps(details, sort_keys=True),
        )
    )


async def _count(db: AsyncSession, *where: Any, model: Any = User) -> int:
    return int(await db.scalar(select(func.count()).select_from(model).where(*where)) or 0)


async def overview(db: AsyncSession) -> AdminOverviewOut:
    period = period_of()
    plans = await db.execute(select(Workspace.plan, func.count()).group_by(Workspace.plan))
    usage = await db.execute(
        select(UsageCounter.metric, func.sum(UsageCounter.count))
        .where(UsageCounter.period == period)
        .group_by(UsageCounter.metric)
    )
    return AdminOverviewOut(
        users=await _count(db),
        active_users=await _count(db, User.status == UserStatus.ACTIVE),
        suspended_users=await _count(db, User.status == UserStatus.SUSPENDED),
        admins=await _count(db, User.is_admin.is_(True)),
        new_users_30d=await _count(db, User.created_at >= utcnow() - timedelta(days=30)),
        workspaces_by_plan={p: int(n) for p, n in plans.all()},
        saved_results=await _count(db, model=OptimizationRun),
        active_api_keys=await _count(db, ApiKey.revoked_at.is_(None), model=ApiKey),
        period=period,
        usage_this_period={m: int(n or 0) for m, n in usage.all()},
        plans=[plan_out(p) for p in PLANS.values()],
    )


async def _personal(db: AsyncSession, user_id: uuid.UUID) -> Workspace | None:
    return await db.scalar(
        select(Workspace)
        .where(
            Workspace.owner_user_id == user_id, Workspace.workspace_type == WorkspaceType.PERSONAL
        )
        .order_by(Workspace.created_at)
        .limit(1)
    )


async def _user_out(db: AsyncSession, user: User) -> AdminUserOut:
    workspace = await _personal(db, user.id)
    runs = usage = 0
    if workspace is not None:
        runs = await _count(db, OptimizationRun.workspace_id == workspace.id, model=OptimizationRun)
        usage = int(
            await db.scalar(
                select(func.coalesce(func.sum(UsageCounter.count), 0)).where(
                    UsageCounter.workspace_id == workspace.id, UsageCounter.period == period_of()
                )
            )
            or 0
        )
    return AdminUserOut(
        id=user.id,
        email=user.email,
        display_name=user.display_name,
        status=str(user.status),
        is_admin=user.is_admin,
        email_verified=user.email_verified,
        created_at=as_utc(user.created_at),
        workspace_id=workspace.id if workspace else None,
        plan=workspace.plan if workspace else None,
        saved_results=runs,
        usage_this_period=usage,
    )


async def list_users(
    db: AsyncSession, query: str | None, limit: int, offset: int
) -> AdminUserListOut:
    where: list[Any] = []
    if query:
        like = f"%{query.strip().lower()}%"
        where.append(or_(User.email.like(like), func.lower(User.display_name).like(like)))
    total = await _count(db, *where)
    users = await db.scalars(
        select(User)
        .where(*where)
        .order_by(User.created_at.desc(), User.id)
        .limit(limit)
        .offset(offset)
    )
    return AdminUserListOut(items=[await _user_out(db, u) for u in users], total=total)


async def update_user(
    db: AsyncSession, actor: User, user_id: uuid.UUID, body: AdminUserUpdate
) -> AdminUserOut:
    user = await db.get(User, user_id)
    if user is None:
        raise NotFound("This user does not exist.")
    if body.status is not None and body.status != user.status:
        if user.id == actor.id:
            raise Conflict("You can't change your own status.", code="cannot_change_self")
        before = str(user.status)
        user.status = UserStatus(body.status)
        if user.status == UserStatus.SUSPENDED:
            await db.execute(
                update(UserSession)
                .where(UserSession.user_id == user.id, UserSession.revoked_at.is_(None))
                .values(revoked_at=utcnow())
            )
        record(db, actor, "user.status", "user", str(user.id), {"from": before, "to": body.status})
    if body.plan is not None:
        if body.plan not in PLANS:
            raise UnknownPlan(f"Unknown plan: {body.plan}", details={"plans": list(PLANS)})
        workspace = await _personal(db, user.id)
        if workspace is None:
            raise NotFound("This user has no workspace.")
        if workspace.plan != body.plan:
            record(
                db,
                actor,
                "workspace.plan",
                "workspace",
                str(workspace.id),
                {"from": workspace.plan, "to": body.plan},
            )
            workspace.plan = body.plan
    await db.commit()
    await db.refresh(user)
    return await _user_out(db, user)


async def audit(db: AsyncSession, limit: int, offset: int) -> AuditListOut:
    total = await _count(db, model=AuditEvent)
    rows = await db.execute(
        select(AuditEvent, User.email)
        .outerjoin(User, User.id == AuditEvent.actor_user_id)
        .order_by(AuditEvent.created_at.desc(), AuditEvent.id)
        .limit(limit)
        .offset(offset)
    )
    return AuditListOut(
        items=[
            AuditEventOut(
                id=e.id,
                created_at=as_utc(e.created_at),
                actor_user_id=e.actor_user_id,
                actor_email=email,
                action=e.action,
                target_type=e.target_type,
                target_id=e.target_id,
                details=json.loads(e.details or "{}"),
            )
            for e, email in rows.all()
        ],
        total=total,
    )
