from __future__ import annotations

import enum
import uuid
from typing import TYPE_CHECKING

from sqlalchemy import Enum, ForeignKey, Integer, String, Uuid
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.db import Base
from app.models._mixins import Timestamps, UUIDPrimaryKey

if TYPE_CHECKING:
    from app.models.user import User


class WorkspaceType(enum.StrEnum):
    PERSONAL = "personal"
    # TEAM arrives with post-launch collaboration (roadmap phase B).


class Workspace(UUIDPrimaryKey, Timestamps, Base):
    __tablename__ = "workspaces"

    owner_user_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("users.id", ondelete="CASCADE"), index=True
    )
    name: Mapped[str] = mapped_column(String(120))
    workspace_type: Mapped[WorkspaceType] = mapped_column(
        Enum(WorkspaceType, name="workspace_type", values_callable=lambda e: [m.value for m in e]),
        default=WorkspaceType.PERSONAL,
    )

    #: Plan id from app.modules.plans.plans.PLANS.
    plan: Mapped[str] = mapped_column(String(32), default="free", server_default="free")
    #: Saved results older than this many days are deleted. Null keeps them until deleted.
    history_retention_days: Mapped[int | None] = mapped_column(Integer)

    owner: Mapped[User] = relationship(back_populates="workspaces")
