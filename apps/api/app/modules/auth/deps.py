from __future__ import annotations

from typing import Annotated

from fastapi import Depends, Request

from app.api.deps import DbSession, SettingsDep
from app.core.errors import NotAuthenticated
from app.models import User
from app.modules.auth import service


async def get_current_user(request: Request, db: DbSession, settings: SettingsDep) -> User:
    token = request.cookies.get(settings.session_cookie_name)
    if not token:
        raise NotAuthenticated("Sign in to continue.")
    session = await service.resolve_session(
        db, token=token, secret=settings.session_secret.get_secret_value()
    )
    if session is None:
        raise NotAuthenticated("Your session has expired. Sign in again.", code="session_expired")
    user = await db.get(User, session.user_id)
    if user is None:
        raise NotAuthenticated("Sign in to continue.")
    return user


CurrentUser = Annotated[User, Depends(get_current_user)]
