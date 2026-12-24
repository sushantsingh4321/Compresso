"""Operations: errors recorded by the API and reported by browsers."""

from __future__ import annotations

import uuid
from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, Index, Integer, String, Uuid
from sqlalchemy.orm import Mapped, mapped_column

from app.core.db import Base
from app.models._mixins import UUIDPrimaryKey, utcnow


class ErrorEvent(UUIDPrimaryKey, Base):
    """One error. API errors hold the exception type and where it was raised, never the
    exception message (it can contain user input); browser reports hold a short message."""

    __tablename__ = "error_events"
    __table_args__ = (Index("ix_error_events_fingerprint_created", "fingerprint", "created_at"),)

    #: "api" or "web".
    source: Mapped[str] = mapped_column(String(8))
    #: Same source, kind, place and route: the same problem.
    fingerprint: Mapped[str] = mapped_column(String(64))
    kind: Mapped[str] = mapped_column(String(120))
    message: Mapped[str] = mapped_column(String(300))
    #: Route template for API errors ("/api/v1/history/{run_id}"), page path for web ones.
    route: Mapped[str] = mapped_column(String(200))
    status: Mapped[int | None] = mapped_column(Integer)
    request_id: Mapped[str | None] = mapped_column(String(64))
    #: Web build or API version that raised it.
    release: Mapped[str | None] = mapped_column(String(64))
    user_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid, ForeignKey("users.id", ondelete="SET NULL"), index=True
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, index=True
    )
