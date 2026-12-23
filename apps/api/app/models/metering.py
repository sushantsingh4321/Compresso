from __future__ import annotations

import uuid
from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, Integer, String, Text, UniqueConstraint, Uuid
from sqlalchemy.orm import Mapped, mapped_column

from app.core.db import Base
from app.models._mixins import UUIDPrimaryKey, utcnow


class UsageCounter(UUIDPrimaryKey, Base):
    """How many times a workspace used a metered feature in one UTC calendar month."""

    __tablename__ = "usage_counters"
    __table_args__ = (
        UniqueConstraint("workspace_id", "period", "metric", name="uq_usage_counters_key"),
    )

    workspace_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("workspaces.id", ondelete="CASCADE"), index=True
    )
    #: UTC month, YYYY-MM.
    period: Mapped[str] = mapped_column(String(7))
    metric: Mapped[str] = mapped_column(String(32))
    count: Mapped[int] = mapped_column(Integer, default=0)


class AuditEvent(UUIDPrimaryKey, Base):
    """An administrative action. Holds ids and changed values, not personal content."""

    __tablename__ = "audit_events"

    actor_user_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid, ForeignKey("users.id", ondelete="SET NULL"), index=True
    )
    action: Mapped[str] = mapped_column(String(64))
    target_type: Mapped[str] = mapped_column(String(32))
    target_id: Mapped[str] = mapped_column(String(64))
    #: JSON object of the change, e.g. {"from": "free", "to": "pro"}.
    details: Mapped[str] = mapped_column(Text, default="{}")
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, index=True
    )
