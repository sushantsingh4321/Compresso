"""Account creation, credential verification and server-side session lifecycle."""

from __future__ import annotations

from datetime import timedelta

from sqlalchemy import select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.errors import Conflict, NotAuthenticated
from app.core.security import (
    hash_password,
    hash_session_token,
    new_session_token,
    password_needs_rehash,
    verify_password,
)
from app.models import User, UserSession, UserStatus, Workspace, WorkspaceType
from app.models._mixins import as_utc, utcnow

INVALID_CREDENTIALS = "Incorrect email or password."
# Refresh last_seen_at at most this often, to avoid a write on every request.
_TOUCH_INTERVAL = timedelta(minutes=5)


def normalise_email(email: str) -> str:
    return email.strip().lower()


async def create_account(
    db: AsyncSession, *, email: str, password: str, display_name: str | None
) -> tuple[User, Workspace]:
    email = normalise_email(email)
    existing = await db.scalar(select(User.id).where(User.email == email))
    if existing is not None:
        raise Conflict("An account with this email already exists.", code="email_taken")

    user = User(email=email, password_hash=hash_password(password), display_name=display_name)
    workspace = Workspace(owner=user, name="Personal", workspace_type=WorkspaceType.PERSONAL)
    db.add_all([user, workspace])
    try:
        await db.flush()
    except IntegrityError as exc:  # concurrent signup with the same email
        await db.rollback()
        raise Conflict("An account with this email already exists.", code="email_taken") from exc
    return user, workspace


async def authenticate(db: AsyncSession, *, email: str, password: str) -> User:
    user = await db.scalar(select(User).where(User.email == normalise_email(email)))
    # verify_password runs a full Argon2 verification even when the user is missing.
    ok = verify_password(user.password_hash if user else None, password)
    if user is None or not ok:
        raise NotAuthenticated(INVALID_CREDENTIALS, code="invalid_credentials")
    if user.status != UserStatus.ACTIVE:
        raise NotAuthenticated("This account is not active.", code="account_inactive")
    if user.password_hash and password_needs_rehash(user.password_hash):
        user.password_hash = hash_password(password)
    return user


async def start_session(
    db: AsyncSession, *, user: User, secret: str, ttl_hours: int
) -> tuple[str, UserSession]:
    token = new_session_token()
    session = UserSession(
        user_id=user.id,
        token_hash=hash_session_token(token, secret),
        expires_at=utcnow() + timedelta(hours=ttl_hours),
    )
    db.add(session)
    await db.flush()
    return token, session


async def resolve_session(db: AsyncSession, *, token: str, secret: str) -> UserSession | None:
    now = utcnow()
    session = await db.scalar(
        select(UserSession).where(UserSession.token_hash == hash_session_token(token, secret))
    )
    if session is None or session.revoked_at is not None or as_utc(session.expires_at) <= now:
        return None
    user = await db.get(User, session.user_id)
    if user is None or user.status != UserStatus.ACTIVE:
        return None
    if now - as_utc(session.last_seen_at) > _TOUCH_INTERVAL:
        session.last_seen_at = now
        await db.commit()
    return session


async def revoke_session(db: AsyncSession, *, token: str, secret: str) -> None:
    await db.execute(
        update(UserSession)
        .where(
            UserSession.token_hash == hash_session_token(token, secret),
            UserSession.revoked_at.is_(None),
        )
        .values(revoked_at=utcnow())
    )


async def personal_workspace(db: AsyncSession, user: User) -> Workspace:
    workspace = await db.scalar(
        select(Workspace)
        .where(
            Workspace.owner_user_id == user.id,
            Workspace.workspace_type == WorkspaceType.PERSONAL,
        )
        .order_by(Workspace.created_at)
        .limit(1)
    )
    if workspace is None:  # self-heal: every user must have one
        workspace = Workspace(owner_user_id=user.id, name="Personal")
        db.add(workspace)
        await db.commit()
    return workspace
