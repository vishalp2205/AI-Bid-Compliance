"""
Tenders and the requirement set extracted from them.

A TenderRequirement is one atomic, checkable condition ("average annual
turnover of at least 2 crore over the last three financial years"). The AI
proposes these; the officer edits them; locking the tender freezes the set so
every bid on that tender is judged against identical criteria.
"""

from __future__ import annotations

from datetime import date, datetime

from sqlalchemy import Boolean, Date, DateTime, ForeignKey, Integer, Numeric, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, TimestampMixin, UUIDPrimaryKeyMixin


class Tender(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "tenders"

    reference_no: Mapped[str] = mapped_column(String(120), unique=True, index=True, nullable=False)
    title: Mapped[str] = mapped_column(String(500), nullable=False)
    organisation: Mapped[str] = mapped_column(String(255), default="Chennai Petroleum Corporation Limited")
    category: Mapped[str | None] = mapped_column(String(120))   # goods | services | works
    description: Mapped[str | None] = mapped_column(Text)

    estimated_value_inr: Mapped[float | None] = mapped_column(Numeric(18, 2))
    emd_amount_inr: Mapped[float | None] = mapped_column(Numeric(18, 2))
    local_content_threshold_pct: Mapped[float | None] = mapped_column(Numeric(5, 2))
    msme_reserved: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)

    published_on: Mapped[date | None] = mapped_column(Date)
    bid_due_on: Mapped[date | None] = mapped_column(Date)

    # A locked tender's requirement set can no longer be edited.
    is_locked: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    locked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    locked_by_id: Mapped[str | None] = mapped_column(ForeignKey("users.id"))

    requirements: Mapped[list[TenderRequirement]] = relationship(
        back_populates="tender", cascade="all, delete-orphan", order_by="TenderRequirement.sort_order"
    )
    bids: Mapped[list[Bid]] = relationship(back_populates="tender")  # noqa: F821


class TenderRequirement(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "tender_requirements"

    tender_id: Mapped[str] = mapped_column(ForeignKey("tenders.id", ondelete="CASCADE"), index=True)

    # Which rule in the YAML rule pack evaluates this requirement.
    rule_key: Mapped[str] = mapped_column(String(120), nullable=False)
    category: Mapped[str] = mapped_column(String(64), nullable=False)  # ComplianceCategory
    label: Mapped[str] = mapped_column(String(500), nullable=False)
    description: Mapped[str | None] = mapped_column(Text)

    is_mandatory: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    weight: Mapped[float] = mapped_column(Numeric(6, 2), default=1.0, nullable=False)

    # Free-form parameters consumed by the rule, e.g. {"min_turnover_inr": 20000000}
    parameters_json: Mapped[str | None] = mapped_column(Text)

    # Provenance of the AI extraction, so the officer can see where it came from.
    source_page: Mapped[int | None] = mapped_column(Integer)
    source_quote: Mapped[str | None] = mapped_column(Text)
    extraction_confidence: Mapped[float | None] = mapped_column(Numeric(4, 3))
    edited_by_officer: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)

    sort_order: Mapped[int] = mapped_column(Integer, default=0, nullable=False)

    tender: Mapped[Tender] = relationship(back_populates="requirements")
