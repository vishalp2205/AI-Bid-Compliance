"""
Portal responses and rule outcomes -- the two inputs to scoring.

PortalVerification rows are per bid, never per bidder. That is deliberate: the
brief requires every tender to be evaluated afresh, so a result verified for
last month's tender does not silently satisfy this month's. `fetched_at` and
`expires_at` drive the "last verified on" stamp shown throughout the UI.
"""

from __future__ import annotations

from datetime import datetime

from sqlalchemy import Boolean, Date, DateTime, ForeignKey, Integer, Numeric, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, TimestampMixin, UUIDPrimaryKeyMixin
from app.models.enums import DataSourceMode, PortalStatus, RuleOutcome


class PortalVerification(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "portal_verifications"

    bid_id: Mapped[str] = mapped_column(ForeignKey("bids.id", ondelete="CASCADE"), index=True)

    source: Mapped[str] = mapped_column(String(40), nullable=False, index=True)   # PortalSource
    lookup_key: Mapped[str | None] = mapped_column(String(120))                   # the number queried
    status: Mapped[str] = mapped_column(String(32), default=PortalStatus.NOT_VERIFIED.value, nullable=False)

    # PROVENANCE OF THE DATA ITSELF. In mock mode this is always "SIMULATED",
    # and the UI renders a visible "Simulated data" chip wherever it appears.
    data_source_mode: Mapped[str] = mapped_column(
        String(16), default=DataSourceMode.SIMULATED.value, nullable=False
    )

    registered_name: Mapped[str | None] = mapped_column(String(500))
    registered_address: Mapped[str | None] = mapped_column(Text)
    valid_from: Mapped[datetime | None] = mapped_column(Date)
    valid_to: Mapped[datetime | None] = mapped_column(Date)

    raw_response_json: Mapped[str | None] = mapped_column(Text)
    message: Mapped[str | None] = mapped_column(Text)
    latency_ms: Mapped[int | None] = mapped_column(Integer)

    fetched_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    expires_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    bid: Mapped[Bid] = relationship(back_populates="portal_verifications")  # noqa: F821

    @property
    def is_stale(self) -> bool:
        """
        True once the cached portal result is past its TTL.

        SQLite has no real timezone-aware DATETIME type -- a value written as
        tz-aware comes back naive after a round trip through it, while
        Postgres preserves the offset. Comparing a naive and an aware
        datetime raises, so a naive value read back is treated as UTC (which
        is what utcnow() / ttl_expiry() always wrote) before comparing.
        """
        from datetime import timezone

        from app.db.base import utcnow

        if self.expires_at is None:
            return False
        expires_at = self.expires_at
        if expires_at.tzinfo is None:
            expires_at = expires_at.replace(tzinfo=timezone.utc)
        return expires_at < utcnow()


class RuleResult(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """
    One evaluated compliance check.

    `outcome` is produced by the deterministic rules engine. An officer may
    override it, in which case `override_outcome` and a MANDATORY
    `override_reason` are recorded and the audit trail keeps both values.
    """

    __tablename__ = "rule_results"

    bid_id: Mapped[str] = mapped_column(ForeignKey("bids.id", ondelete="CASCADE"), index=True)
    requirement_id: Mapped[str | None] = mapped_column(
        ForeignKey("tender_requirements.id", ondelete="SET NULL")
    )

    rule_key: Mapped[str] = mapped_column(String(120), index=True, nullable=False)
    rule_version: Mapped[str | None] = mapped_column(String(40))
    category: Mapped[str] = mapped_column(String(64), nullable=False)   # ComplianceCategory
    label: Mapped[str] = mapped_column(String(500), nullable=False)

    outcome: Mapped[str] = mapped_column(
        String(32), default=RuleOutcome.NEEDS_HUMAN_REVIEW.value, nullable=False
    )
    reason: Mapped[str | None] = mapped_column(Text)      # human-readable, always populated
    weight: Mapped[float] = mapped_column(Numeric(6, 2), default=1.0, nullable=False)
    is_hard_fail: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)

    # JSON list of {document_id, page, bbox, quoted_span} plus portal refs.
    evidence_json: Mapped[str | None] = mapped_column(Text)

    # --- officer override --------------------------------------------------
    override_outcome: Mapped[str | None] = mapped_column(String(32))
    override_reason: Mapped[str | None] = mapped_column(Text)
    overridden_by_id: Mapped[str | None] = mapped_column(ForeignKey("users.id"))
    overridden_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    bid: Mapped[Bid] = relationship(back_populates="rule_results")  # noqa: F821

    @property
    def effective_outcome(self) -> str:
        """What the score actually uses: the override if present, else the rule."""
        return self.override_outcome or self.outcome
