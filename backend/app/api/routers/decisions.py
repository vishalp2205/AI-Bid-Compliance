"""
Phase 4: the officer's final decision, and overriding one rule outcome.

Both endpoints require a written reason (enforced by the request schema, not
just convention) and both append to the audit trail via the decisions
service -- these are the two write paths in the whole platform where a
human, not a rule or a model, is the thing that changes an outcome.
"""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.routers.compliance import _rule_result_out
from app.core.deps import get_current_user, require_officer
from app.db.session import get_db
from app.models.bid import Bid, Score
from app.models.user import User
from app.models.verification import RuleResult
from app.schemas.compliance import ScoreOut
from app.schemas.decision import BidDecisionOut, DecisionIn, OverrideOut, RuleOverrideIn
from app.services.decisions.service import clear_override, override_rule_result, record_decision
from app.services.scoring.service import recompute_score

router = APIRouter(tags=["decisions"])


def _get_bid_or_404(db: Session, bid_id: str) -> Bid:
    bid = db.get(Bid, bid_id)
    if bid is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, f"No bid with id {bid_id}.")
    return bid


def _get_rule_result_or_404(db: Session, bid_id: str, rule_result_id: str) -> RuleResult:
    row = db.get(RuleResult, rule_result_id)
    if row is None or row.bid_id != bid_id:
        raise HTTPException(status.HTTP_404_NOT_FOUND, f"No rule result {rule_result_id} on bid {bid_id}.")
    return row


@router.post("/bids/{bid_id}/decision", response_model=BidDecisionOut, summary="Record the officer's final decision")
def post_decision(
    bid_id: str, payload: DecisionIn, db: Session = Depends(get_db), user: User = Depends(require_officer),
) -> BidDecisionOut:
    bid = _get_bid_or_404(db, bid_id)
    score = db.scalar(select(Score).where(Score.bid_id == bid.id))
    try:
        bid = record_decision(db, bid, score, payload.decision, payload.reason, user)
    except ValueError as exc:
        raise HTTPException(status.HTTP_409_CONFLICT, str(exc)) from exc
    return _bid_decision_out(bid)


@router.get("/bids/{bid_id}/decision", response_model=BidDecisionOut, summary="Read back the recorded decision, if any")
def get_decision(bid_id: str, db: Session = Depends(get_db), _: User = Depends(get_current_user)) -> BidDecisionOut:
    bid = _get_bid_or_404(db, bid_id)
    return _bid_decision_out(bid)


def _bid_decision_out(bid: Bid) -> BidDecisionOut:
    # BidDecisionOut.bid_id names the FK-style field the schema exposes; the
    # ORM's own primary-key attribute is Bid.id, so model_validate(from_attributes=True)
    # can't map it automatically -- build the schema explicitly, same pattern as
    # _rule_result_out()/_recommendation_out() in api/routers/compliance.py.
    return BidDecisionOut(
        bid_id=bid.id,
        stage=bid.stage,
        decision=bid.decision,
        decision_reason=bid.decision_reason,
        decided_at=bid.decided_at,
        decided_by_id=bid.decided_by_id,
    )


@router.post(
    "/bids/{bid_id}/rule-results/{rule_result_id}/override",
    response_model=OverrideOut,
    summary="Override one rule's outcome and re-score the bid",
)
def post_override(
    bid_id: str, rule_result_id: str, payload: RuleOverrideIn,
    db: Session = Depends(get_db), user: User = Depends(require_officer),
) -> OverrideOut:
    bid = _get_bid_or_404(db, bid_id)
    rule_result = _get_rule_result_or_404(db, bid_id, rule_result_id)
    rule_result = override_rule_result(db, bid, rule_result, payload.outcome, payload.reason, user)
    return _rescore_and_respond(db, bid, rule_result, user)


@router.delete(
    "/bids/{bid_id}/rule-results/{rule_result_id}/override",
    response_model=OverrideOut,
    summary="Clear a previously recorded override and re-score the bid",
)
def delete_override(
    bid_id: str, rule_result_id: str, db: Session = Depends(get_db), user: User = Depends(require_officer),
) -> OverrideOut:
    bid = _get_bid_or_404(db, bid_id)
    rule_result = _get_rule_result_or_404(db, bid_id, rule_result_id)
    rule_result = clear_override(db, bid, rule_result, user)
    return _rescore_and_respond(db, bid, rule_result, user)


def _rescore_and_respond(db: Session, bid: Bid, rule_result: RuleResult, user: User) -> OverrideOut:
    try:
        _, score = recompute_score(db, bid, user)
    except ValueError as exc:
        raise HTTPException(status.HTTP_409_CONFLICT, str(exc)) from exc
    db.refresh(rule_result)
    return OverrideOut(rule_result=_rule_result_out(rule_result), score=ScoreOut.model_validate(score, from_attributes=True))
