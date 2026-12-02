"""Trigger and read back Portal Adapter Layer verification for a bid."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.deps import get_current_user, require_officer
from app.db.session import get_db
from app.models.bid import Bid
from app.models.enums import PortalSource
from app.models.user import User
from app.models.verification import PortalVerification
from app.schemas.portal import PortalVerificationOut, RunVerificationRequest
from app.services.portals.service import run_verifications

router = APIRouter(tags=["portals"])


def _get_bid_or_404(db: Session, bid_id: str) -> Bid:
    bid = db.get(Bid, bid_id)
    if bid is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, f"No bid with id {bid_id}.")
    return bid


@router.post(
    "/bids/{bid_id}/portal-verifications",
    response_model=list[PortalVerificationOut],
    summary="Run (or re-run) the Portal Adapter Layer for this bid",
)
def verify_bid(
    bid_id: str, payload: RunVerificationRequest,
    db: Session = Depends(get_db), user: User = Depends(require_officer),
) -> list[PortalVerificationOut]:
    bid = _get_bid_or_404(db, bid_id)

    sources = None
    if payload.sources:
        try:
            sources = [PortalSource(s) for s in payload.sources]
        except ValueError as exc:
            raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, f"Unknown portal source: {exc}") from exc

    results = run_verifications(db, bid, user, sources=sources)
    return [PortalVerificationOut.model_validate(r, from_attributes=True).model_copy(
        update={"is_stale": r.is_stale}) for r in results]


@router.get("/bids/{bid_id}/portal-verifications", response_model=list[PortalVerificationOut])
def list_verifications(bid_id: str, db: Session = Depends(get_db),
                        _: User = Depends(get_current_user)) -> list[PortalVerificationOut]:
    _get_bid_or_404(db, bid_id)
    rows = db.scalars(
        select(PortalVerification).where(PortalVerification.bid_id == bid_id).order_by(PortalVerification.source)
    ).all()
    return [PortalVerificationOut.model_validate(r, from_attributes=True).model_copy(
        update={"is_stale": r.is_stale}) for r in rows]
