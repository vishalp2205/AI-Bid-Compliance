"""
Two things an officer does that this codebase treats as genuinely
consequential, and therefore always requires a written reason and always
appends to the audit trail:

  1. Recording the bid's final decision -- qualify / disqualify / seek
     clarification. This is what the whole platform exists to support and
     never doesn't; the brief is explicit that "the final decision...
     shall remain with the Procurement Officer," so this is the one write
     path in the codebase that turns a recommendation into a record.
  2. Overriding one rule's outcome -- e.g. the debarment portal genuinely was
     a false positive, or a document an officer has independently confirmed
     makes a NEEDS_HUMAN_REVIEW into a PASS. `RuleResult.effective_outcome`
     is what scoring actually reads, so an override changes the score; that
     is the whole point of recording it rather than silently editing the
     rule engine's own output.
"""

from __future__ import annotations

from sqlalchemy.orm import Session

from app.db.base import utcnow
from app.models.bid import Bid, Score
from app.models.enums import AuditAction, BidStage
from app.models.user import User
from app.models.verification import RuleResult
from app.services.audit import record_event


def record_decision(db: Session, bid: Bid, score: Score | None, decision: str, reason: str, actor: User) -> Bid:
    if score is None:
        raise ValueError("Run compliance evaluation for this bid before recording a decision.")

    bid.decision = decision
    bid.decision_reason = reason
    bid.decided_at = utcnow()
    bid.decided_by_id = actor.id
    bid.stage = BidStage.DECIDED.value
    bid.stage_updated_at = utcnow()
    db.commit()
    db.refresh(bid)

    record_event(
        db, action=AuditAction.DECISION_RECORDED, actor=actor, entity_type="bid", entity_id=bid.id,
        bid_id=bid.id, summary=f"Recorded decision '{decision}' for bid {bid.bid_reference}: {reason}",
        new_value={"decision": decision, "reason": reason},
    )
    return bid


def override_rule_result(db: Session, bid: Bid, rule_result: RuleResult, outcome: str, reason: str, actor: User) -> RuleResult:
    previous = rule_result.override_outcome or rule_result.outcome

    rule_result.override_outcome = outcome
    rule_result.override_reason = reason
    rule_result.overridden_by_id = actor.id
    rule_result.overridden_at = utcnow()
    db.commit()
    db.refresh(rule_result)

    record_event(
        db, action=AuditAction.CHECK_OVERRIDDEN, actor=actor, entity_type="rule_result", entity_id=rule_result.id,
        bid_id=bid.id,
        summary=f"Overrode '{rule_result.label}' from {previous} to {outcome} on bid {bid.bid_reference}: {reason}",
        previous_value=previous, new_value=outcome,
    )
    return rule_result


def clear_override(db: Session, bid: Bid, rule_result: RuleResult, actor: User) -> RuleResult:
    if rule_result.override_outcome is None:
        return rule_result

    previous = rule_result.override_outcome
    rule_result.override_outcome = None
    rule_result.override_reason = None
    rule_result.overridden_by_id = None
    rule_result.overridden_at = None
    db.commit()
    db.refresh(rule_result)

    record_event(
        db, action=AuditAction.CHECK_OVERRIDDEN, actor=actor, entity_type="rule_result", entity_id=rule_result.id,
        bid_id=bid.id,
        summary=f"Cleared the override on '{rule_result.label}' for bid {bid.bid_reference}; "
                f"reverted to the rules engine's own outcome ({rule_result.outcome}).",
        previous_value=previous, new_value=rule_result.outcome,
    )
    return rule_result
