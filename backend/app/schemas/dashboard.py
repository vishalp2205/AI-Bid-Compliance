"""Response body for the officer dashboard's tile row and review queue."""

from __future__ import annotations

from pydantic import BaseModel


class BidQueueItem(BaseModel):
    id: str
    bid_reference: str
    tender_reference_no: str
    tender_title: str
    bidder_legal_name: str
    risk_level: str | None
    overall_score: float | None


class DashboardSummaryOut(BaseModel):
    awaiting_verification: int
    high_risk_bids: int
    checks_automated_today: int
    average_compliance_score: float | None
    bids_awaiting_review: list[BidQueueItem]
