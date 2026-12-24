"""Private beta: invitations, feedback and optimization measurements."""

from __future__ import annotations

import uuid
from datetime import datetime

from sqlalchemy import JSON, DateTime, ForeignKey, Index, Integer, String, Text, Uuid
from sqlalchemy.orm import Mapped, mapped_column

from app.core.db import Base
from app.models._mixins import UUIDPrimaryKey, utcnow


class Invite(UUIDPrimaryKey, Base):
    """An invitation to sign up while signups are invite-only.

    Only a SHA-256 hash of the code is stored; the code is shown once, when created.
    """

    __tablename__ = "invites"

    code_hash: Mapped[str] = mapped_column(String(64), unique=True)
    #: First characters of the code, so administrators can tell invites apart.
    code_prefix: Mapped[str] = mapped_column(String(8))
    #: When set, only this address can use the invite.
    email: Mapped[str | None] = mapped_column(String(320))
    note: Mapped[str | None] = mapped_column(String(200))
    max_uses: Mapped[int] = mapped_column(Integer, default=1)
    uses: Mapped[int] = mapped_column(Integer, default=0)
    expires_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    revoked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_by: Mapped[uuid.UUID | None] = mapped_column(
        Uuid, ForeignKey("users.id", ondelete="SET NULL")
    )
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class Feedback(UUIDPrimaryKey, Base):
    """Something a user told us: a bug, an idea, or a rating of an optimization result.

    Texts of a result are stored only when the user ticks "include the texts".
    """

    __tablename__ = "feedback"
    __table_args__ = (Index("ix_feedback_status_created", "status", "created_at"),)

    user_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("users.id", ondelete="CASCADE"), index=True
    )
    kind: Mapped[str] = mapped_column(String(16))
    message: Mapped[str] = mapped_column(Text, default="")
    #: Web page the feedback was sent from, e.g. /workspace/text.
    page: Mapped[str | None] = mapped_column(String(200))
    #: For results: did the optimized text keep the meaning? "kept" or "changed".
    meaning: Mapped[str | None] = mapped_column(String(16))
    #: For results: rule ids of the edits the user says changed the meaning.
    rule_ids: Mapped[list[str]] = mapped_column(JSON, default=list)
    mode: Mapped[str | None] = mapped_column(String(16))
    level: Mapped[str | None] = mapped_column(String(16))
    model_id: Mapped[str | None] = mapped_column(String(64))
    original_text: Mapped[str | None] = mapped_column(Text)
    optimized_text: Mapped[str | None] = mapped_column(Text)
    status: Mapped[str] = mapped_column(String(16), default="new")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    reviewed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class OptimizationEvent(UUIDPrimaryKey, Base):
    """Counts from one optimization request, to measure real savings. Never any text."""

    __tablename__ = "optimization_events"
    __table_args__ = (Index("ix_optimization_events_created", "created_at"),)

    workspace_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("workspaces.id", ondelete="CASCADE"), index=True
    )
    #: "web" (browser session) or "api" (developer API key).
    via: Mapped[str] = mapped_column(String(8))
    mode: Mapped[str] = mapped_column(String(16))
    level: Mapped[str] = mapped_column(String(16))
    model_id: Mapped[str] = mapped_column(String(64))
    tokenizer_id: Mapped[str] = mapped_column(String(64))
    count_kind: Mapped[str] = mapped_column(String(32))
    characters: Mapped[int] = mapped_column(Integer)
    original_tokens: Mapped[int | None] = mapped_column(Integer)
    #: Tokens of the rule-based candidate with its default edits applied.
    rules_tokens: Mapped[int | None] = mapped_column(Integer)
    #: Tokens of the candidate Compresso selected (rules or Claude).
    selected_tokens: Mapped[int | None] = mapped_column(Integer)
    selected_source: Mapped[str] = mapped_column(String(8))
    edits_total: Mapped[int] = mapped_column(Integer)
    edits_default: Mapped[int] = mapped_column(Integer)
    verdict: Mapped[str] = mapped_column(String(16))
    llm_status: Mapped[str] = mapped_column(String(16))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
