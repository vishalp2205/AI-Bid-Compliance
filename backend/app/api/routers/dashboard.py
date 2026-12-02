"""
The officer dashboard: the four headline tiles plus the "bids awaiting your
review" queue on the Dashboard page.

Nothing here is a new source of truth -- every number is derived from bids,
scores, portal verifications and rule results that Phase 2/3/4's own
services already wrote. This endpoint only aggregates what's there. It was
left as a placeholder ("Available in Phase 4") since Phase 1; now that
Phase 4 is done, it has the data to actually be real.
"""

from __future__ import annotations

from datetime import datetime, timezone

from fastapi import APIRouter, Depends
from sqlalchemy import case, func, select
from sqlalchemy.orm import Session

from app.core.deps import get_current_user
from app.db.session import get_db
from app.models.bid import Bid, Score
from app.models.bidder import Bidder
from app.models.enums import BidStage, RiskLevel
from app.models.tender import Tender
from app.models.user import User
from app.models.verification import PortalVerification, RuleResult
from app.schemas.dashboard import BidQueueItem, DashboardSummaryOut

router = APIRouter(tags=["dashboard"])


@router.get(
    "/dashboard/summary",
    response_model=DashboardSummaryOut,
    summary="Officer dashboard tiles and review queue",
)
def dashboard_summary(db: Session = Depends(get_db), _: User = Depends(get_current_user)) -> DashboardSummaryOut:
    today_start = datetime.now(timezone.utc).replace(hour=0, minute=0, second=0, microsecond=0)

    total_bids = db.scalar(select(func.count(Bid.id))) or 0
    verified_bid_count = db.scalar(select(func.count(func.distinct(PortalVerification.bid_id)))) or 0
    awaiting_verification = max(total_bids - verified_bid_count, 0)

    high_risk_bids = db.scalar(
        select(func.count(Score.id)).where(
            Score.risk_level.in_([RiskLevel.HIGH.value, RiskLevel.CRITICAL.value])
        )
    ) or 0

    portal_checks_today = db.scalar(
        select(func.count(PortalVerification.id)).where(PortalVerification.updated_at >= today_start)
    ) or 0
    rule_checks_today = db.scalar(
        select(func.count(RuleResult.id)).where(RuleResult.updated_at >= today_start)
    ) or 0
    checks_automated_today = portal_checks_today + rule_checks_today

    average_compliance_score = db.scalar(select(func.avg(Score.overall_score)))

    # Officers should see the riskiest bids first, not just the oldest ones.
    risk_rank = case(
        (Score.risk_level == RiskLevel.CRITICAL.value, 0),
        (Score.risk_level == RiskLevel.HIGH.value, 1),
        (Score.risk_level == RiskLevel.MEDIUM.value, 2),
        (Score.risk_level == RiskLevel.LOW.value, 3),
        else_=4,
    )
    queue_rows = db.execute(
        select(Bid, Score, Tender.reference_no, Tender.title, Bidder.legal_name)
        .join(Tender, Bid.tender_id == Tender.id)
        .join(Bidder, Bid.bidder_id == Bidder.id)
        .outerjoin(Score, Score.bid_id == Bid.id)
        .where(Bid.stage == BidStage.OFFICER_REVIEW.value)
        .order_by(risk_rank, Score.overall_score.asc())
    ).all()

    bids_awaiting_review = [
        BidQueueItem(
            id=bid.id,
            bid_reference=bid.bid_reference,
            tender_reference_no=ref_no,
            tender_title=title,
            bidder_legal_name=legal_name,
            risk_level=score.risk_level if score else None,
            overall_score=float(score.overall_score) if score else None,
        )
        for bid, score, ref_no, title, legal_name in queue_rows
    ]

    return DashboardSummaryOut(
        awaiting_verification=awaiting_verification,
        high_risk_bids=high_risk_bids,
        checks_automated_today=checks_automated_today,
        average_compliance_score=(
            float(average_compliance_score) if average_compliance_score is not None else None
        ),
        bids_awaiting_review=bids_awaiting_review,
    )
