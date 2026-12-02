"""
Runs every applicable adapter for one bid and persists the results.

Deliberately per-BID, never per-bidder: a bidder verified clean on an earlier
tender gets checked again from scratch here, because PortalVerification rows
belong to the bid. See ARCHITECTURE.md section 7 for why that matters.
"""

from __future__ import annotations

import json
from datetime import date

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.logging import get_logger
from app.db.base import utcnow
from app.models.bid import Bid
from app.models.enums import AuditAction, PortalSource
from app.models.user import User
from app.models.verification import PortalVerification
from app.services.audit import record_event
from app.services.portals.adapters import ADAPTERS
from app.services.portals.base import dispatch, ttl_expiry

log = get_logger(__name__)

# All twelve run for every bid. A source that does not apply to this bidder
# (no CIN, no EPFO code, ...) reports NOT_APPLICABLE rather than being
# skipped -- the officer should see that it was checked, not wonder why it's
# missing from the list.
ALL_SOURCES = list(PortalSource)


def _as_date(value: str | None) -> date | None:
    """Adapters hand back ISO date strings (they cross a JSON boundary in
    sandbox/live mode); the column is a real Date, so parse here, once."""
    if not value:
        return None
    try:
        return date.fromisoformat(value)
    except ValueError:
        return None


def run_verifications(
    db: Session, bid: Bid, actor: User, *, sources: list[PortalSource] | None = None
) -> list[PortalVerification]:
    """Run (or re-run) portal verification for a bid. Returns the updated rows."""
    targets = sources or ALL_SOURCES
    payload = {"bidder": bid.bidder, "bid": bid}

    existing_by_source = {
        row.source: row
        for row in db.scalars(
            select(PortalVerification).where(PortalVerification.bid_id == bid.id)
        ).all()
    }

    results: list[PortalVerification] = []
    for source in targets:
        adapter = ADAPTERS[source]
        outcome = dispatch(adapter, payload)

        row = existing_by_source.get(source.value)
        if row is None:
            row = PortalVerification(bid_id=bid.id, source=source.value)
            db.add(row)

        row.lookup_key = outcome.lookup_key
        row.status = outcome.status.value
        row.data_source_mode = outcome.data_source_mode.value
        row.registered_name = outcome.registered_name
        row.registered_address = outcome.registered_address
        row.valid_from = _as_date(outcome.valid_from)
        row.valid_to = _as_date(outcome.valid_to)
        row.message = outcome.message
        row.latency_ms = outcome.latency_ms
        row.raw_response_json = json.dumps(outcome.raw_response) if outcome.raw_response else None
        row.fetched_at = utcnow()
        row.expires_at = ttl_expiry()

        results.append(row)

    db.commit()
    for row in results:
        db.refresh(row)

    record_event(
        db,
        action=AuditAction.PORTAL_VERIFIED,
        actor=actor,
        entity_type="bid",
        entity_id=bid.id,
        bid_id=bid.id,
        summary=f"Ran {len(results)} portal verification(s) for bid {bid.bid_reference}",
        new_value={r.source: r.status for r in results},
    )

    log.info("portal_verification_complete", extra={"bid_id": bid.id, "count": len(results)})
    return results
