"""Feedback from users: bugs, ideas, and ratings of optimization results."""

from __future__ import annotations

import uuid
from datetime import timedelta

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.errors import NotFound, RateLimited
from app.models import Feedback, User
from app.models._mixins import utcnow
from app.modules.admin.service import record
from app.modules.beta.schemas import (
    AdminFeedbackListOut,
    AdminFeedbackOut,
    FeedbackOut,
    FeedbackRequest,
    FeedbackStatus,
    FeedbackUpdate,
)

#: Per user per day; generous for real use, stops a script filling the table.
DAILY_LIMIT = 50


def _out(f: Feedback) -> FeedbackOut:
    return FeedbackOut(
        id=f.id,
        kind=f.kind,
        message=f.message,
        page=f.page,
        meaning=f.meaning,
        rule_ids=list(f.rule_ids or []),
        mode=f.mode,
        level=f.level,
        model_id=f.model_id,
        includes_texts=f.original_text is not None or f.optimized_text is not None,
        status=f.status,
        created_at=f.created_at,
    )


def _admin_out(f: Feedback, email: str | None) -> AdminFeedbackOut:
    return AdminFeedbackOut(
        **_out(f).model_dump(),
        user_email=email,
        original_text=f.original_text,
        optimized_text=f.optimized_text,
        reviewed_at=f.reviewed_at,
    )


async def submit(db: AsyncSession, user: User, body: FeedbackRequest) -> FeedbackOut:
    since = utcnow() - timedelta(days=1)
    recent = await db.scalar(
        select(func.count())
        .select_from(Feedback)
        .where(Feedback.user_id == user.id, Feedback.created_at >= since)
    )
    if int(recent or 0) >= DAILY_LIMIT:
        raise RateLimited("You've sent a lot of feedback today. Thank you! Try again tomorrow.")
    item = Feedback(
        user_id=user.id,
        kind=body.kind,
        message=body.message,
        page=body.page,
        meaning=body.meaning,
        rule_ids=body.rule_ids,
        mode=body.mode,
        level=body.level,
        model_id=body.model_id,
        original_text=body.original_text,
        optimized_text=body.optimized_text,
        status="new",
        created_at=utcnow(),
    )
    db.add(item)
    await db.commit()
    return _out(item)


async def mine(db: AsyncSession, user: User) -> list[FeedbackOut]:
    rows = await db.scalars(
        select(Feedback)
        .where(Feedback.user_id == user.id)
        .order_by(Feedback.created_at.desc())
        .limit(100)
    )
    return [_out(f) for f in rows]


async def admin_list(
    db: AsyncSession,
    status: FeedbackStatus | None,
    kind: str | None,
    limit: int,
    offset: int,
) -> AdminFeedbackListOut:
    where = []
    if status:
        where.append(Feedback.status == status)
    if kind:
        where.append(Feedback.kind == kind)
    total = await db.scalar(select(func.count()).select_from(Feedback).where(*where))
    rows = await db.execute(
        select(Feedback, User.email)
        .outerjoin(User, User.id == Feedback.user_id)
        .where(*where)
        .order_by(Feedback.created_at.desc())
        .limit(limit)
        .offset(offset)
    )
    return AdminFeedbackListOut(
        items=[_admin_out(f, email) for f, email in rows.all()], total=int(total or 0)
    )


async def admin_update(
    db: AsyncSession, admin: User, feedback_id: uuid.UUID, body: FeedbackUpdate
) -> AdminFeedbackOut:
    item = await db.get(Feedback, feedback_id)
    if item is None:
        raise NotFound("No such feedback.", code="feedback_not_found")
    if item.status != body.status:
        record(
            db,
            admin,
            "feedback.status",
            "feedback",
            str(item.id),
            {"from": item.status, "to": body.status},
        )
        item.status = body.status
        item.reviewed_at = utcnow() if body.status != "new" else None
        await db.commit()
    user = await db.get(User, item.user_id)
    return _admin_out(item, user.email if user else None)
