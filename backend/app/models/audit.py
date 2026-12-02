"""
Append-only audit trail and bidder clarification requests.

Nothing in the application updates or deletes an AuditEvent. Every state change
appends a new row carrying the actor, the previous value, the new value and the
versions of the rule pack and model in force at the time.
"""

from __future__ import annotations

from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base, TimestampMixin, UUIDPrimaryKeyMixin
from app.models.enums import ClarificationStatus


class AuditEvent(UUIDPrimaryKeyMixin, Base):
    """Immutable. No updated_at, because a row is never updated."""

    __tablename__ = "audit_events"

    occurred_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, index=True
    )

    actor_id: Mapped[str | None] = mapped_column(ForeignKey("users.id"))
    actor_email: Mapped[str | None] = mapped_column(String(255))  # denormalised: survives user deletion
    actor_role: Mapped[str | None] = mapped_column(String(32))

    action: Mapped[str] = mapped_column(String(64), nullable=False, index=True)  # AuditAction
    entity_type: Mapped[str | None] = mapped_column(String(64))
    entity_id: Mapped[str | None] = mapped_column(String(36), index=True)
    bid_id: Mapped[str | None] = mapped_column(String(36), index=True)

    summary: Mapped[str | None] = mapped_column(Text)
    previous_value: Mapped[str | None] = mapped_column(Text)
    new_value: Mapped[str | None] = mapped_column(Text)

    rule_pack_version: Mapped[str | None] = mapped_column(String(40))
    model_version: Mapped[str | None] = mapped_column(String(120))

    ip_address: Mapped[str | None] = mapped_column(String(64))
    user_agent: Mapped[str | None] = mapped_column(String(500))


class ClarificationRequest(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "clarification_requests"

    bid_id: Mapped[str] = mapped_column(ForeignKey("bids.id", ondelete="CASCADE"), index=True)
    rule_result_id: Mapped[str | None] = mapped_column(
        ForeignKey("rule_results.id", ondelete="SET NULL")
    )

    subject: Mapped[str] = mapped_column(String(500), nullable=False)
    body: Mapped[str] = mapped_column(Text, nullable=False)   # AI-drafted, officer-editable
    status: Mapped[str] = mapped_column(
        String(32), default=ClarificationStatus.DRAFT.value, nullable=False
    )

    drafted_by_id: Mapped[str | None] = mapped_column(ForeignKey("users.id"))
    sent_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    due_by: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    response_text: Mapped[str | None] = mapped_column(Text)
    responded_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
