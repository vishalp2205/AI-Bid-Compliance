"""Read-only bid listing, enough for Phase 2's document upload screen.
The full bid detail schema (score, rule results, decision) arrives in Phase 4."""

from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel


class BidListItem(BaseModel):
    id: str
    bid_reference: str
    stage: str
    tender_reference_no: str
    tender_title: str
    bidder_legal_name: str
    document_count: int
    created_at: datetime

    model_config = {"from_attributes": True}


class BidOut(BidListItem):
    submitted_at: datetime | None = None
