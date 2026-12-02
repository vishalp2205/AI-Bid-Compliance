"""Phase 4: draft, edit, send, and record responses to bidder clarification
requests. See services/clarifications/service.py for what "send" actually
means in this prototype (it does not dispatch a real message anywhere)."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.deps import get_current_user, require_officer
from app.db.session import get_db
from app.models.audit import ClarificationRequest
from app.models.bid import Bid
from app.models.user import User
from app.models.verification import RuleResult
from app.schemas.clarification import (
    ClarificationDraftIn,
    ClarificationEditIn,
    ClarificationOut,
    ClarificationResponseIn,
)
from app.services.clarifications.service import (
    close_clarification,
    draft_clarification,
    record_response,
    send_clarification,
    update_draft,
)

router = APIRouter(tags=["clarifications"])


def _get_bid_or_404(db: Session, bid_id: str) -> Bid:
    bid = db.get(Bid, bid_id)
    if bid is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, f"No bid with id {bid_id}.")
    return bid


def _get_clarification_or_404(db: Session, bid_id: str, clarification_id: str) -> ClarificationRequest:
    row = db.get(ClarificationRequest, clarification_id)
    if row is None or row.bid_id != bid_id:
        raise HTTPException(status.HTTP_404_NOT_FOUND, f"No clarification {clarification_id} on bid {bid_id}.")
    return row


@router.post("/bids/{bid_id}/clarifications", response_model=ClarificationOut, summary="Draft a clarification request")
def post_clarification(
    bid_id: str, payload: ClarificationDraftIn, db: Session = Depends(get_db), user: User = Depends(require_officer),
) -> ClarificationOut:
    bid = _get_bid_or_404(db, bid_id)
    rule_result = db.get(RuleResult, payload.rule_result_id)
    if rule_result is None or rule_result.bid_id != bid_id:
        raise HTTPException(status.HTTP_404_NOT_FOUND, f"No rule result {payload.rule_result_id} on bid {bid_id}.")
    clarification = draft_clarification(db, bid, rule_result, user)
    return ClarificationOut.model_validate(clarification, from_attributes=True)


@router.get("/bids/{bid_id}/clarifications", response_model=list[ClarificationOut])
def list_clarifications(bid_id: str, db: Session = Depends(get_db), _: User = Depends(get_current_user)) -> list[ClarificationOut]:
    _get_bid_or_404(db, bid_id)
    rows = db.scalars(
        select(ClarificationRequest).where(ClarificationRequest.bid_id == bid_id).order_by(ClarificationRequest.created_at)
    ).all()
    return [ClarificationOut.model_validate(r, from_attributes=True) for r in rows]


@router.patch(
    "/bids/{bid_id}/clarifications/{clarification_id}", response_model=ClarificationOut,
    summary="Edit a draft clarification before sending it",
)
def patch_clarification(
    bid_id: str, clarification_id: str, payload: ClarificationEditIn,
    db: Session = Depends(get_db), user: User = Depends(require_officer),
) -> ClarificationOut:
    _get_bid_or_404(db, bid_id)
    clarification = _get_clarification_or_404(db, bid_id, clarification_id)
    try:
        clarification = update_draft(db, clarification, payload.subject, payload.body)
    except ValueError as exc:
        raise HTTPException(status.HTTP_409_CONFLICT, str(exc)) from exc
    return ClarificationOut.model_validate(clarification, from_attributes=True)


@router.post(
    "/bids/{bid_id}/clarifications/{clarification_id}/send", response_model=ClarificationOut,
    summary="Send the clarification request (simulated -- no real message is dispatched)",
)
def post_send(
    bid_id: str, clarification_id: str, db: Session = Depends(get_db), user: User = Depends(require_officer),
) -> ClarificationOut:
    bid = _get_bid_or_404(db, bid_id)
    clarification = _get_clarification_or_404(db, bid_id, clarification_id)
    try:
        clarification = send_clarification(db, bid, clarification, user)
    except ValueError as exc:
        raise HTTPException(status.HTTP_409_CONFLICT, str(exc)) from exc
    return ClarificationOut.model_validate(clarification, from_attributes=True)


@router.post(
    "/bids/{bid_id}/clarifications/{clarification_id}/respond", response_model=ClarificationOut,
    summary="Record the bidder's response",
)
def post_respond(
    bid_id: str, clarification_id: str, payload: ClarificationResponseIn,
    db: Session = Depends(get_db), user: User = Depends(require_officer),
) -> ClarificationOut:
    bid = _get_bid_or_404(db, bid_id)
    clarification = _get_clarification_or_404(db, bid_id, clarification_id)
    try:
        clarification = record_response(db, bid, clarification, payload.response_text, user)
    except ValueError as exc:
        raise HTTPException(status.HTTP_409_CONFLICT, str(exc)) from exc
    return ClarificationOut.model_validate(clarification, from_attributes=True)


@router.post(
    "/bids/{bid_id}/clarifications/{clarification_id}/close", response_model=ClarificationOut,
    summary="Close a clarification request",
)
def post_close(
    bid_id: str, clarification_id: str, db: Session = Depends(get_db), user: User = Depends(require_officer),
) -> ClarificationOut:
    bid = _get_bid_or_404(db, bid_id)
    clarification = _get_clarification_or_404(db, bid_id, clarification_id)
    clarification = close_clarification(db, bid, clarification, user)
    return ClarificationOut.model_validate(clarification, from_attributes=True)
