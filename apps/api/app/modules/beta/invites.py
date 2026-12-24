"""Invitations for an invite-only private beta."""

from __future__ import annotations

import hashlib
import secrets
import uuid
from datetime import timedelta
from urllib.parse import quote

from sqlalchemy import func, or_, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings
from app.core.errors import AppError, NotFound
from app.models import Invite, User
from app.models._mixins import as_utc, utcnow
from app.modules.admin.service import record
from app.modules.beta.schemas import (
    CreateInviteRequest,
    InviteCreatedOut,
    InviteListOut,
    InviteOut,
    InviteStatus,
)

PREFIX = "inv_"


class InviteRequired(AppError):
    status_code = 403
    code = "invite_required"


class InviteInvalid(AppError):
    status_code = 422
    code = "invite_invalid"


REQUIRED = "Compresso is in private beta: signing up needs an invitation."


def hash_code(code: str) -> str:
    return hashlib.sha256(code.strip().encode()).hexdigest()


def status_of(invite: Invite) -> InviteStatus:
    if invite.revoked_at is not None:
        return "revoked"
    if invite.uses >= invite.max_uses:
        return "used"
    if invite.expires_at is not None and as_utc(invite.expires_at) <= utcnow():
        return "expired"
    return "active"


def _out(invite: Invite, creator: str | None, accounts: int) -> InviteOut:
    return InviteOut(
        id=invite.id,
        code_prefix=invite.code_prefix,
        email=invite.email,
        note=invite.note,
        max_uses=invite.max_uses,
        uses=invite.uses,
        status=status_of(invite),
        expires_at=invite.expires_at,
        revoked_at=invite.revoked_at,
        created_by_email=creator,
        created_at=invite.created_at,
        accounts=accounts,
    )


def link_for(settings: Settings, code: str) -> str:
    return f"{settings.public_web_url.rstrip('/')}/signup?invite={quote(code)}"


async def create(
    db: AsyncSession, admin: User, body: CreateInviteRequest, settings: Settings
) -> InviteCreatedOut:
    code = PREFIX + secrets.token_urlsafe(18)
    invite = Invite(
        code_hash=hash_code(code),
        code_prefix=code[:8],
        email=body.email.lower() if body.email else None,
        note=body.note.strip() if body.note and body.note.strip() else None,
        max_uses=body.max_uses,
        uses=0,
        expires_at=utcnow() + timedelta(days=body.expires_in_days)
        if body.expires_in_days
        else None,
        created_by=admin.id,
        created_at=utcnow(),
    )
    db.add(invite)
    await db.flush()
    record(
        db,
        admin,
        "invite.create",
        "invite",
        str(invite.id),
        {"max_uses": body.max_uses, "for_email": bool(body.email)},
    )
    await db.commit()
    return InviteCreatedOut(
        invite=_out(invite, admin.email, 0), code=code, link=link_for(settings, code)
    )


async def list_invites(db: AsyncSession) -> InviteListOut:
    accounts = (
        select(User.invite_id, func.count().label("n"))
        .where(User.invite_id.is_not(None))
        .group_by(User.invite_id)
        .subquery()
    )
    creator = User.__table__.alias("creator")
    rows = await db.execute(
        select(Invite, creator.c.email, func.coalesce(accounts.c.n, 0))
        .outerjoin(creator, creator.c.id == Invite.created_by)
        .outerjoin(accounts, accounts.c.invite_id == Invite.id)
        .order_by(Invite.created_at.desc())
        .limit(500)
    )
    return InviteListOut(items=[_out(i, email, int(n)) for i, email, n in rows.all()])


async def revoke(db: AsyncSession, admin: User, invite_id: uuid.UUID) -> InviteOut:
    invite = await db.get(Invite, invite_id)
    if invite is None:
        raise NotFound("No such invite.", code="invite_not_found")
    if invite.revoked_at is None:
        invite.revoked_at = utcnow()
        record(db, admin, "invite.revoke", "invite", str(invite.id), {})
        await db.commit()
    creator = await db.get(User, invite.created_by) if invite.created_by else None
    n = await db.scalar(select(func.count()).select_from(User).where(User.invite_id == invite.id))
    return _out(invite, creator.email if creator else None, int(n or 0))


async def redeem(db: AsyncSession, code: str | None, email: str) -> Invite:
    """Use one place on an invite for a new account with this email, or raise.

    Runs in the caller's transaction, so a signup that fails later gives the place back.
    """
    if not code or not code.strip():
        raise InviteRequired(REQUIRED)
    invite = await db.scalar(select(Invite).where(Invite.code_hash == hash_code(code)))
    if invite is None:
        raise InviteInvalid("This invitation code is not valid. Check the link you were sent.")
    status = status_of(invite)
    if status == "revoked":
        raise InviteInvalid("This invitation was withdrawn.")
    if status == "expired":
        raise InviteInvalid("This invitation has expired. Ask for a new one.")
    if status == "used":
        raise InviteInvalid("This invitation has already been used.")
    if invite.email and invite.email != email.strip().lower():
        raise InviteInvalid("This invitation is for a different email address.")
    now = utcnow()
    result = await db.execute(
        update(Invite)
        .where(
            Invite.id == invite.id,
            Invite.uses < Invite.max_uses,
            Invite.revoked_at.is_(None),
            or_(Invite.expires_at.is_(None), Invite.expires_at > now),
        )
        .values(uses=Invite.uses + 1)
        .execution_options(synchronize_session=False)
    )
    if not getattr(result, "rowcount", 0):  # another signup took the last place
        raise InviteInvalid("This invitation has already been used.")
    return invite
