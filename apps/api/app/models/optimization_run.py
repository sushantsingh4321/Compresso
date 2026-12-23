from __future__ import annotations

import uuid

from sqlalchemy import ForeignKey, Index, Integer, String, Text, Uuid
from sqlalchemy.orm import Mapped, mapped_column

from app.core.db import Base
from app.models._mixins import Timestamps, UUIDPrimaryKey


class OptimizationRun(UUIDPrimaryKey, Timestamps, Base):
    """A result the user chose to save. Holds both texts, so it is only written on request.

    Token counts and the verification verdict are computed by the server when the run
    is saved, not taken from the client.
    """

    __tablename__ = "optimization_runs"
    __table_args__ = (
        Index("ix_optimization_runs_workspace_created", "workspace_id", "created_at"),
    )

    workspace_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("workspaces.id", ondelete="CASCADE")
    )
    #: Optional project; deleting the project keeps the run, ungrouped.
    project_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid, ForeignKey("projects.id", ondelete="SET NULL"), index=True
    )
    user_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("users.id", ondelete="CASCADE"), index=True
    )
    title: Mapped[str] = mapped_column(String(120))
    mode: Mapped[str] = mapped_column(String(16))
    level: Mapped[str] = mapped_column(String(16))
    source: Mapped[str] = mapped_column(String(16))
    model_id: Mapped[str] = mapped_column(String(64))
    tokenizer_id: Mapped[str] = mapped_column(String(64))
    count_kind: Mapped[str] = mapped_column(String(32))
    original_text: Mapped[str] = mapped_column(Text)
    optimized_text: Mapped[str] = mapped_column(Text)
    original_tokens: Mapped[int | None] = mapped_column(Integer)
    optimized_tokens: Mapped[int | None] = mapped_column(Integer)
    edits_total: Mapped[int] = mapped_column(Integer)
    edits_accepted: Mapped[int] = mapped_column(Integer)
    verdict: Mapped[str] = mapped_column(String(16))
