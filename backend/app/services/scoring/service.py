"""
Orchestrates one bid through rules evaluation and scoring, and persists the
result.

`evaluate_bid_compliance` is what `/bids/{id}/compliance/evaluate` calls: run
the rules engine fresh, then score it. `recompute_score` (Phase 4) is what an
officer's rule override triggers: it re-scores from the bid's *existing*
RuleResult rows without re-running the rules engine, so the override an
officer just recorded isn't immediately overwritten by a fresh evaluation
that has no idea about it.
"""

from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.logging import get_logger
from app.db.base import utcnow
from app.models.bid import Bid, Score
from app.models.enums import AuditAction, BidStage
from app.models.user import User
from app.models.verification import RuleResult
from app.services.audit import record_event
from app.services.rules.engine import evaluate_bid, rule_pack_version
from app.services.scoring.engine import RuleOutcomeInput, compute_score

log = get_logger(__name__)


def _persist_score(
    db: Session, bid: Bid, rule_results: list[RuleResult], actor: User, *, log_rules_evaluated: bool
) -> Score:
    inputs = [
        RuleOutcomeInput(
            category=r.category,
            outcome=r.effective_outcome,
            weight=float(r.weight),
            is_hard_fail=r.is_hard_fail,
            label=r.label,
        )
        for r in rule_results
    ]
    result = compute_score(inputs)

    score = db.scalar(select(Score).where(Score.bid_id == bid.id))
    if score is None:
        score = Score(bid_id=bid.id)
        db.add(score)

    score.overall_score = result.overall_score
    score.statutory_score = result.category_scores.get("statutory", 100.0)
    score.tender_pq_score = result.category_scores.get("tender_pq", 100.0)
    score.technical_score = result.category_scores.get("technical", 100.0)
    score.financial_instrument_score = result.category_scores.get("financial_instrument", 100.0)
    score.integrity_score = result.category_scores.get("integrity", 100.0)
    score.risk_level = result.risk_level
    score.risk_override_reason = result.risk_override_reason
    score.checks_total = result.checks_total
    score.checks_passed = result.checks_passed
    score.checks_failed = result.checks_failed
    score.checks_needing_review = result.checks_needing_review
    score.rule_pack_version = rule_pack_version()
    score.computed_at = utcnow()

    # A bid already decided keeps its stage -- re-scoring after an override
    # must not silently reopen a bid the officer already finalised.
    if bid.stage != BidStage.DECIDED.value:
        bid.stage = BidStage.OFFICER_REVIEW.value
        bid.stage_updated_at = utcnow()

    db.commit()
    db.refresh(score)
    for r in rule_results:
        db.refresh(r)

    if log_rules_evaluated:
        record_event(
            db, action=AuditAction.RULES_EVALUATED, actor=actor, entity_type="bid", entity_id=bid.id,
            bid_id=bid.id, rule_pack_version=score.rule_pack_version,
            summary=f"Evaluated {len(rule_results)} rule(s) for bid {bid.bid_reference}.",
            new_value={r.rule_key: r.outcome for r in rule_results},
        )
    record_event(
        db, action=AuditAction.SCORE_COMPUTED, actor=actor, entity_type="bid", entity_id=bid.id,
        bid_id=bid.id, rule_pack_version=score.rule_pack_version,
        summary=f"Computed compliance score {score.overall_score} ({score.risk_level}) for bid {bid.bid_reference}.",
        new_value={
            "overall_score": float(score.overall_score),
            "risk_level": score.risk_level,
        },
    )
    log.info(
        "compliance_scored",
        extra={"bid_id": bid.id, "overall_score": float(score.overall_score), "risk_level": score.risk_level},
    )
    return score


def evaluate_bid_compliance(db: Session, bid: Bid, actor: User) -> tuple[list[RuleResult], Score]:
    """Run the rules engine, score the result, and persist both."""
    rule_results = evaluate_bid(db, bid)
    score = _persist_score(db, bid, rule_results, actor, log_rules_evaluated=True)
    return rule_results, score


def recompute_score(db: Session, bid: Bid, actor: User) -> tuple[list[RuleResult], Score]:
    """Re-score from this bid's existing rule results (e.g. after an officer
    override changed one row's effective_outcome), without re-running the
    rules engine -- an override must not be immediately clobbered by a fresh
    evaluation that has no idea about it."""
    rule_results = db.scalars(select(RuleResult).where(RuleResult.bid_id == bid.id)).all()
    if not rule_results:
        raise ValueError("This bid has no rule results yet -- run compliance evaluation first.")
    score = _persist_score(db, bid, rule_results, actor, log_rules_evaluated=False)
    return rule_results, score


def pending_requirements(rule_results: list[RuleResult]) -> list[RuleResult]:
    """Mandatory-in-spirit checks that are not (yet) a clean PASS -- what the
    officer still needs to look at before deciding. NOT_APPLICABLE is, by
    definition, nothing to look at."""
    from app.models.enums import RuleOutcome

    return [
        r for r in rule_results
        if r.effective_outcome not in (RuleOutcome.PASS.value, RuleOutcome.NOT_APPLICABLE.value)
    ]
