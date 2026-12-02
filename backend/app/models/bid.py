"""A bidder's submission against one tender, plus its computed score."""

from __future__ import annotations

from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, Numeric, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, TimestampMixin, UUIDPrimaryKeyMixin
from app.models.enums import BidStage, RiskLevel


class Bid(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "bids"
    __table_args__ = (UniqueConstraint("tender_id", "bidder_id", name="uq_bid_tender_bidder"),)

    tender_id: Mapped[str] = mapped_column(ForeignKey("tenders.id", ondelete="CASCADE"), index=True)
    bidder_id: Mapped[str] = mapped_column(ForeignKey("bidders.id", ondelete="CASCADE"), index=True)

    bid_reference: Mapped[str] = mapped_column(String(120), index=True, nullable=False)
    submitted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    # Where this bid currently sits in the 8-stage pipeline.
    stage: Mapped[str] = mapped_column(
        String(40), default=BidStage.BID_INTAKE.value, nullable=False, index=True
    )
    stage_updated_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    stage_error: Mapped[str | None] = mapped_column(Text)

    # The officer's final call. Null until stage == decided.
    decision: Mapped[str | None] = mapped_column(String(32))
    decision_reason: Mapped[str | None] = mapped_column(Text)
    decided_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    decided_by_id: Mapped[str | None] = mapped_column(ForeignKey("users.id"))

    tender: Mapped[Tender] = relationship(back_populates="bids")          # noqa: F821
    bidder: Mapped[Bidder] = relationship(back_populates="bids")          # noqa: F821
    documents: Mapped[list[BidDocument]] = relationship(                  # noqa: F821
        back_populates="bid", cascade="all, delete-orphan"
    )
    rule_results: Mapped[list[RuleResult]] = relationship(                # noqa: F821
        back_populates="bid", cascade="all, delete-orphan"
    )
    portal_verifications: Mapped[list[PortalVerification]] = relationship(  # noqa: F821
        back_populates="bid", cascade="all, delete-orphan"
    )
    score: Mapped[Score | None] = relationship(
        back_populates="bid", cascade="all, delete-orphan", uselist=False
    )
    ai_recommendation: Mapped[AiRecommendation | None] = relationship(  # noqa: F821
        back_populates="bid", cascade="all, delete-orphan", uselist=False
    )


class Score(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """
    The computed compliance score for a bid.

    IMPORTANT: this row is produced by the deterministic scoring service from
    rule outcomes. The LLM never writes here. `risk_level` can disagree with
    `overall_score` -- an active debarment or a statutory hard-fail pins risk to
    CRITICAL no matter how high the number is -- and `risk_override_reason`
    records exactly why, so the UI can explain the discrepancy.
    """

    __tablename__ = "scores"

    bid_id: Mapped[str] = mapped_column(
        ForeignKey("bids.id", ondelete="CASCADE"), unique=True, index=True
    )

    overall_score: Mapped[float] = mapped_column(Numeric(5, 2), default=0, nullable=False)
    statutory_score: Mapped[float] = mapped_column(Numeric(5, 2), default=0, nullable=False)
    tender_pq_score: Mapped[float] = mapped_column(Numeric(5, 2), default=0, nullable=False)
    technical_score: Mapped[float] = mapped_column(Numeric(5, 2), default=0, nullable=False)
    financial_instrument_score: Mapped[float] = mapped_column(Numeric(5, 2), default=0, nullable=False)
    integrity_score: Mapped[float] = mapped_column(Numeric(5, 2), default=0, nullable=False)

    risk_level: Mapped[str] = mapped_column(String(20), default=RiskLevel.MEDIUM.value, nullable=False)
    risk_override_reason: Mapped[str | None] = mapped_column(Text)

    checks_total: Mapped[int] = mapped_column(default=0, nullable=False)
    checks_passed: Mapped[int] = mapped_column(default=0, nullable=False)
    checks_failed: Mapped[int] = mapped_column(default=0, nullable=False)
    checks_needing_review: Mapped[int] = mapped_column(default=0, nullable=False)

    # Reproducibility: which rule pack and which model produced this result.
    rule_pack_version: Mapped[str | None] = mapped_column(String(40))
    model_version: Mapped[str | None] = mapped_column(String(120))
    computed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    bid: Mapped[Bid] = relationship(back_populates="score")
