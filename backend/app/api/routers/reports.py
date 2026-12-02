"""Generate the downloadable PDF compliance report for a bid."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Response, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.deps import get_current_user
from app.db.session import get_db
from app.models.bid import Bid, Score
from app.models.enums import AuditAction
from app.models.recommendation import AiRecommendation
from app.models.user import User
from app.models.verification import RuleResult
from app.services.audit import record_event
from app.services.reports.generator import generate_compliance_report_pdf

router = APIRouter(tags=["reports"])


@router.post(
    "/bids/{bid_id}/reports",
    summary="Generate the compliance report PDF for this bid",
    response_class=Response,
)
def post_report(bid_id: str, db: Session = Depends(get_db), user: User = Depends(get_current_user)) -> Response:
    bid = db.get(Bid, bid_id)
    if bid is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, f"No bid with id {bid_id}.")

    score = db.scalar(select(Score).where(Score.bid_id == bid_id))
    rule_results = db.scalars(
        select(RuleResult).where(RuleResult.bid_id == bid_id).order_by(RuleResult.category, RuleResult.label)
    ).all()
    recommendation = db.scalar(select(AiRecommendation).where(AiRecommendation.bid_id == bid_id))

    pdf_bytes = generate_compliance_report_pdf(bid, score, rule_results, recommendation, generated_by=user.full_name or user.email)

    record_event(
        db, action=AuditAction.REPORT_GENERATED, actor=user, entity_type="bid", entity_id=bid.id,
        bid_id=bid.id, summary=f"Generated the compliance report PDF for bid {bid.bid_reference}.",
    )

    filename = f"compliance-report-{bid.bid_reference.replace('/', '_')}.pdf"
    return Response(
        content=pdf_bytes, media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )
