"""
Loads the YAML rule pack and evaluates every requirement on a bid's tender.

`evaluate_bid` builds one `EvalContext` from the bid's current portal
verification and extracted-field rows, then upserts one `RuleResult` per
`TenderRequirement` -- matching the upsert-by-natural-key pattern already
used by the portal service (services/portals/service.py), so re-running
evaluation after new documents are uploaded or portal data refreshed updates
the existing rows rather than duplicating them.
"""

from __future__ import annotations

import json
from functools import lru_cache
from pathlib import Path

import yaml
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.logging import get_logger
from app.models.bid import Bid
from app.models.document import BidDocument, ExtractedField
from app.models.enums import RuleOutcome
from app.models.tender import TenderRequirement
from app.models.verification import PortalVerification, RuleResult
from app.services.rules.evaluators import EVALUATORS, EvalContext, EvalOutcome

log = get_logger(__name__)

PACK_PATH = Path(__file__).with_name("pack.yaml")


@lru_cache
def load_rule_pack() -> dict:
    with PACK_PATH.open(encoding="utf-8") as fh:
        return yaml.safe_load(fh)


def rule_pack_version() -> str:
    return str(load_rule_pack().get("version", "unknown"))


def _is_hard_fail(rule_key: str) -> bool:
    rules = load_rule_pack().get("rules", {})
    entry = rules.get(rule_key)
    return bool(entry and entry.get("hard_fail"))


def _build_context(db: Session, bid: Bid, requirement: TenderRequirement) -> EvalContext:
    portal_rows = db.scalars(
        select(PortalVerification).where(PortalVerification.bid_id == bid.id)
    ).all()
    portal_by_source = {row.source: row for row in portal_rows}

    field_rows = db.scalars(select(ExtractedField).where(ExtractedField.bid_id == bid.id)).all()
    fields_by_key: dict[str, list[ExtractedField]] = {}
    for row in field_rows:
        fields_by_key.setdefault(row.field_key, []).append(row)
    for rows in fields_by_key.values():
        rows.sort(key=lambda r: (r.confidence or 0), reverse=True)

    doc_rows = db.scalars(select(BidDocument).where(BidDocument.bid_id == bid.id)).all()
    documents_by_type: dict[str, list[BidDocument]] = {}
    for doc in doc_rows:
        documents_by_type.setdefault(doc.doc_type, []).append(doc)

    parameters = json.loads(requirement.parameters_json) if requirement.parameters_json else {}

    return EvalContext(
        bidder=bid.bidder,
        parameters=parameters,
        portal_by_source=portal_by_source,
        fields_by_key=fields_by_key,
        documents_by_type=documents_by_type,
    )


def _evaluate_one(db: Session, bid: Bid, requirement: TenderRequirement) -> EvalOutcome:
    evaluator = EVALUATORS.get(requirement.rule_key)
    if evaluator is None:
        return EvalOutcome(
            RuleOutcome.NEEDS_HUMAN_REVIEW,
            f"No automated check is registered for rule '{requirement.rule_key}'. An officer must assess this manually.",
        )
    ctx = _build_context(db, bid, requirement)
    try:
        return evaluator(ctx)
    except Exception as exc:  # noqa: BLE001 -- one bad rule must not break the whole evaluation
        log.warning(
            "rule_evaluation_error",
            extra={"rule_key": requirement.rule_key, "bid_id": bid.id, "error": str(exc)[:300]},
        )
        return EvalOutcome(
            RuleOutcome.NEEDS_HUMAN_REVIEW,
            f"This check could not be evaluated automatically ({type(exc).__name__}). An officer must assess it manually.",
        )


def evaluate_bid(db: Session, bid: Bid) -> list[RuleResult]:
    """Evaluate every requirement on the bid's tender and upsert the results."""
    requirements = db.scalars(
        select(TenderRequirement)
        .where(TenderRequirement.tender_id == bid.tender_id)
        .order_by(TenderRequirement.sort_order)
    ).all()

    existing = {
        row.rule_key: row
        for row in db.scalars(select(RuleResult).where(RuleResult.bid_id == bid.id)).all()
    }

    version = rule_pack_version()
    results: list[RuleResult] = []
    for requirement in requirements:
        outcome = _evaluate_one(db, bid, requirement)

        row = existing.get(requirement.rule_key)
        if row is None:
            row = RuleResult(bid_id=bid.id, rule_key=requirement.rule_key)
            db.add(row)

        row.requirement_id = requirement.id
        row.rule_version = version
        row.category = requirement.category
        row.label = requirement.label
        row.outcome = outcome.outcome.value
        row.reason = outcome.reason
        row.weight = requirement.weight
        row.is_hard_fail = _is_hard_fail(requirement.rule_key)
        row.evidence_json = json.dumps(outcome.evidence) if outcome.evidence else None
        # An earlier officer override survives re-evaluation -- re-running the
        # rules engine (e.g. after a new document arrives) must not silently
        # discard a documented human decision.
        results.append(row)

    db.commit()
    for row in results:
        db.refresh(row)
    return results
