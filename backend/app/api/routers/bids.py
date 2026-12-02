"""
Minimal read-only bid listing.

This is intentionally thin -- decisions, scoring and the compliance
checklist arrive in Phase 3/4. What Phase 2 needs is a way for the officer
to find a bid to upload documents against, so that's all this router does.
"""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.deps import get_current_user
from app.db.session import get_db
from app.models.bid import Bid
from app.models.bidder import Bidder
from app.models.document import BidDocument
from app.models.tender import Tender
from app.models.user import User
from app.schemas.bid import BidListItem, BidOut

router = APIRouter(prefix="/bids", tags=["bids"])


@router.get("", response_model=list[BidListItem])
def list_bids(db: Session = Depends(get_db), _: User = Depends(get_current_user)) -> list[BidListItem]:
    doc_counts = dict(
        db.execute(
            select(BidDocument.bid_id, func.count(BidDocument.id)).group_by(BidDocument.bid_id)
        ).all()
    )
    rows = db.execute(
        select(Bid, Tender.reference_no, Tender.title, Bidder.legal_name)
        .join(Tender, Bid.tender_id == Tender.id)
        .join(Bidder, Bid.bidder_id == Bidder.id)
        .order_by(Bid.created_at)
    ).all()

    return [
        BidListItem(
            id=bid.id, bid_reference=bid.bid_reference, stage=bid.stage,
            tender_reference_no=ref_no, tender_title=title, bidder_legal_name=legal_name,
            document_count=doc_counts.get(bid.id, 0), created_at=bid.created_at,
        )
        for bid, ref_no, title, legal_name in rows
    ]


@router.get("/{bid_id}", response_model=BidOut)
def get_bid(bid_id: str, db: Session = Depends(get_db), _: User = Depends(get_current_user)) -> BidOut:
    row = db.execute(
        select(Bid, Tender.reference_no, Tender.title, Bidder.legal_name)
        .join(Tender, Bid.tender_id == Tender.id)
        .join(Bidder, Bid.bidder_id == Bidder.id)
        .where(Bid.id == bid_id)
    ).first()
    if row is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, f"No bid with id {bid_id}.")
    bid, ref_no, title, legal_name = row
    doc_count = db.scalar(select(func.count(BidDocument.id)).where(BidDocument.bid_id == bid_id))

    return BidOut(
        id=bid.id, bid_reference=bid.bid_reference, stage=bid.stage,
        tender_reference_no=ref_no, tender_title=title, bidder_legal_name=legal_name,
        document_count=doc_count or 0, created_at=bid.created_at, submitted_at=bid.submitted_at,
    )
