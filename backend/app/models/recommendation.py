"""
The AI recommendation engine's output for one bid.

Deliberately a separate table from Score (see the docstring on Score in
bid.py: "the LLM never writes here"). This keeps the deterministic score --
produced solely by the rules engine -- structurally impossible to confuse
with the LLM's narrative recommendation, even though both are shown side by
side on the compliance dashboard.

`ai_suggested_decision` intentionally does not reuse the name `decision`
(that column lives on Bid and is the officer's actual, final call) -- the
prefix is there so no query or API response can accidentally present the
AI's suggestion as though it were the recorded decision.
"""

from __future__ import annotations

from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, Numeric, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, TimestampMixin, UUIDPrimaryKeyMixin


class AiRecommendation(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "ai_recommendations"

    bid_id: Mapped[str] = mapped_column(
        ForeignKey("bids.id", ondelete="CASCADE"), unique=True, index=True
    )

    ai_suggested_decision: Mapped[str] = mapped_column(String(32), nullable=False)  # DecisionType
    confidence: Mapped[float] = mapped_column(Numeric(4, 3), default=0.5, nullable=False)

    summary: Mapped[str] = mapped_column(Text, nullable=False)
    key_concerns_json: Mapped[str | None] = mapped_column(Text)
    citations_json: Mapped[str | None] = mapped_column(Text)

    model_provider: Mapped[str | None] = mapped_column(String(40))
    model_name: Mapped[str | None] = mapped_column(String(120))
    # "template" | "llm_replay" | "llm_recorded" | "llm_live" -- shown in the
    # UI so nobody mistakes a deterministic fallback for a live model call.
    generation_mode: Mapped[str] = mapped_column(String(20), default="template", nullable=False)
    rule_pack_version: Mapped[str | None] = mapped_column(String(40))
    generated_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    bid: Mapped[Bid] = relationship(back_populates="ai_recommendation")  # noqa: F821
