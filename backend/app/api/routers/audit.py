"""
Read-only audit trail endpoints.

Deliberately open to every authenticated role, including viewer -- the
seeded viewer account (`viewer@demo.codestrix.in`) is explicitly an
"Internal Audit" persona (see seeds/seed_data.py), and the audit trail is
the one thing that persona exists to read. There is no write path here:
AuditEvent has no update or delete anywhere in the codebase (services/audit.py).
"""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.deps import get_current_user
from app.db.session import get_db
from app.models.audit import AuditEvent
from app.models.bid import Bid
from app.models.user import User
from app.schemas.audit import AuditEventOut

router = APIRouter(tags=["audit"])

_MAX_LIMIT = 200


@router.get("/bids/{bid_id}/audit", response_model=list[AuditEventOut], summary="Audit events for one bid")
def list_bid_audit_events(
    bid_id: str, limit: int = Query(50, ge=1, le=_MAX_LIMIT), offset: int = Query(0, ge=0),
    db: Session = Depends(get_db), _: User = Depends(get_current_user),
) -> list[AuditEventOut]:
    if db.get(Bid, bid_id) is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, f"No bid with id {bid_id}.")
    rows = db.scalars(
        select(AuditEvent).where(AuditEvent.bid_id == bid_id)
        .order_by(AuditEvent.occurred_at.desc()).offset(offset).limit(limit)
    ).all()
    return [AuditEventOut.model_validate(r, from_attributes=True) for r in rows]


@router.get("/audit", response_model=list[AuditEventOut], summary="Global audit trail, filterable")
def list_audit_events(
    limit: int = Query(50, ge=1, le=_MAX_LIMIT), offset: int = Query(0, ge=0),
    action: str | None = Query(None), bid_id: str | None = Query(None),
    db: Session = Depends(get_db), _: User = Depends(get_current_user),
) -> list[AuditEventOut]:
    stmt = select(AuditEvent)
    if action:
        stmt = stmt.where(AuditEvent.action == action)
    if bid_id:
        stmt = stmt.where(AuditEvent.bid_id == bid_id)
    stmt = stmt.order_by(AuditEvent.occurred_at.desc()).offset(offset).limit(limit)
    rows = db.scalars(stmt).all()
    return [AuditEventOut.model_validate(r, from_attributes=True) for r in rows]
