"""
A bidding firm.

Registration identifiers live here because they belong to the firm, not to any
one bid. Portal verification results, however, are recorded per bid so that
"verified in a previous tender" never silently carries over -- see the
PortalVerification model and its TTL.
"""

from __future__ import annotations

from sqlalchemy import Boolean, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, TimestampMixin, UUIDPrimaryKeyMixin


class Bidder(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "bidders"

    legal_name: Mapped[str] = mapped_column(String(500), index=True, nullable=False)
    trade_name: Mapped[str | None] = mapped_column(String(500))
    constitution: Mapped[str | None] = mapped_column(String(120))  # proprietorship | partnership | pvt_ltd ...

    pan: Mapped[str | None] = mapped_column(String(10), index=True)
    gstin: Mapped[str | None] = mapped_column(String(15), index=True)
    udyam_number: Mapped[str | None] = mapped_column(String(30), index=True)
    cin: Mapped[str | None] = mapped_column(String(21), index=True)
    epfo_code: Mapped[str | None] = mapped_column(String(30))
    esic_code: Mapped[str | None] = mapped_column(String(30))
    nsic_reg_no: Mapped[str | None] = mapped_column(String(40))
    startup_india_no: Mapped[str | None] = mapped_column(String(40))

    msme_category: Mapped[str | None] = mapped_column(String(20))   # micro | small | medium
    is_msme: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)

    registered_address: Mapped[str | None] = mapped_column(Text)
    state: Mapped[str | None] = mapped_column(String(120))
    contact_email: Mapped[str | None] = mapped_column(String(255))
    contact_phone: Mapped[str | None] = mapped_column(String(40))

    bids: Mapped[list[Bid]] = relationship(back_populates="bidder")  # noqa: F821
