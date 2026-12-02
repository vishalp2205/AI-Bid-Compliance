"""
The AI recommendation engine.

The brief asks for "an AI-generated recommendation to the Procurement
Officer" that identifies gaps and explains itself with evidence -- and is
explicit that "the final decision regarding qualification/disqualification
shall remain with the Procurement Officer." Both halves of that shape this
module:

  1. The *decision hint* (qualify / disqualify / seek_clarification) and the
     *key concerns* list are computed deterministically from the rule
     results and score that scoring/service.py already produced -- the same
     facts the officer can see in the compliance dashboard. The LLM is never
     the thing that decides a hard fail is a hard fail; it explains one.

  2. The *narrative* -- the paragraph a human actually reads -- is produced
     one of two ways:
       - a template composed directly from those deterministic facts, always
         available, no network or API key required; or
       - an LLM call (Anthropic), grounded with RAG-retrieved passages from
         this bid's own documents for the specific concerns raised, when
         LLM_RECORD_MODE / ANTHROPIC_API_KEY make that possible.
     Either way `ai_suggested_decision` is clearly non-binding -- schemas and
     the frontend never call it "decision", only "AI-suggested decision".

LLM_RECORD_MODE (see Phase 1 handoff -- "hosted API default with recorded
fixtures for a deterministic offline demo"):
  - "replay": never calls the network. Loads a previously recorded fixture
    keyed by the bid + the exact set of rule outcomes that produced it; if
    none exists, falls back to the template narrative rather than guessing.
  - "record": calls the live API if ANTHROPIC_API_KEY is set, and writes the
    response as a fixture for future replay. No key -> falls back to the
    template, same as replay-with-no-fixture.
  - anything else ("live"): calls the API every time, does not persist a
    fixture.
A missing anthropic package, a missing key, or a network error at any point
degrades to the template narrative -- this module never raises for that.
"""

from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.logging import get_logger
from app.db.base import utcnow
from app.models.bid import Bid, Score
from app.models.enums import AuditAction, DecisionType, RuleOutcome
from app.models.recommendation import AiRecommendation
from app.models.tender import TenderRequirement
from app.models.user import User
from app.models.verification import RuleResult
from app.services.audit import record_event
from app.services.llm.client import generate_grounded_text
from app.services.rag.service import retrieve_evidence

log = get_logger(__name__)

_CONCERN_OUTCOMES = (RuleOutcome.FAIL.value, RuleOutcome.WARN.value, RuleOutcome.NEEDS_HUMAN_REVIEW.value)


@dataclass
class Facts:
    hard_fails: list[RuleResult]
    mandatory_fails: list[RuleResult]
    other_fails: list[RuleResult]
    needs_review: list[RuleResult]
    passing: list[RuleResult]


def _build_facts(rule_results: list[RuleResult], mandatory_by_key: dict[str, bool]) -> Facts:
    hard_fails, mandatory_fails, other_fails, needs_review, passing = [], [], [], [], []
    for r in rule_results:
        outcome = r.effective_outcome
        if outcome == RuleOutcome.PASS.value:
            passing.append(r)
        elif outcome == RuleOutcome.FAIL.value and r.is_hard_fail:
            hard_fails.append(r)
        elif outcome == RuleOutcome.FAIL.value and mandatory_by_key.get(r.rule_key, True):
            mandatory_fails.append(r)
        elif outcome == RuleOutcome.FAIL.value:
            other_fails.append(r)
        elif outcome in (RuleOutcome.WARN.value, RuleOutcome.NEEDS_HUMAN_REVIEW.value):
            needs_review.append(r)
    return Facts(hard_fails, mandatory_fails, other_fails, needs_review, passing)


def _decision_hint(facts: Facts) -> tuple[str, float]:
    if facts.hard_fails or facts.mandatory_fails:
        confidence = 0.9 if not facts.needs_review else 0.75
        return DecisionType.DISQUALIFY.value, confidence
    if facts.needs_review:
        return DecisionType.SEEK_CLARIFICATION.value, 0.6
    if facts.other_fails:
        return DecisionType.SEEK_CLARIFICATION.value, 0.55
    return DecisionType.QUALIFY.value, 0.85


def _concern_rules(facts: Facts, limit: int = 5) -> list[RuleResult]:
    ranked = [*facts.hard_fails, *facts.mandatory_fails, *facts.needs_review, *facts.other_fails]
    return ranked[:limit]


def _template_narrative(bid: Bid, score: Score, facts: Facts, decision_hint: str) -> str:
    lines = [
        f"Bid {bid.bid_reference} scores {float(score.overall_score):.1f}/100 overall "
        f"and is classified {score.risk_level.upper()} risk."
    ]
    if score.risk_override_reason:
        lines.append(score.risk_override_reason)

    if facts.hard_fails:
        labels = "; ".join(r.label for r in facts.hard_fails)
        lines.append(f"Hard-fail check(s) triggered: {labels}. These override the numeric score.")
    if facts.mandatory_fails:
        labels = "; ".join(f"{r.label} ({r.reason})" for r in facts.mandatory_fails)
        lines.append(f"Mandatory requirement(s) not met: {labels}")
    if facts.needs_review:
        labels = "; ".join(r.label for r in facts.needs_review)
        lines.append(f"Item(s) needing officer review before a decision: {labels}")
    if not (facts.hard_fails or facts.mandatory_fails or facts.needs_review):
        lines.append("No mandatory requirement failed and nothing is outstanding for review.")

    hint_text = {
        DecisionType.DISQUALIFY.value: "the evidence supports disqualification unless the bidder "
        "can address the failed requirement(s) above",
        DecisionType.SEEK_CLARIFICATION.value: "a clarification should be sought before a decision is made",
        DecisionType.QUALIFY.value: "the bid appears to meet the tender's compliance requirements",
    }[decision_hint]
    lines.append(f"AI-suggested next step: {hint_text}. This is a recommendation only -- the qualification "
                 "or disqualification decision rests with the Procurement Officer.")
    return " ".join(lines)


def _fixture_key(bid: Bid, rule_results: list[RuleResult], rule_pack_version: str) -> str:
    signature = "|".join(sorted(f"{r.rule_key}:{r.effective_outcome}" for r in rule_results))
    digest = hashlib.sha256(signature.encode("utf-8")).hexdigest()[:16]
    safe_ref = bid.bid_reference.replace("/", "_")
    return f"{safe_ref}__{rule_pack_version}__{digest}"


def _llm_prompt(bid: Bid, score: Score, facts: Facts, evidence: list[str]) -> str:
    concerns = "\n".join(f"- {r.label}: {r.reason}" for r in _concern_rules(facts))
    evidence_block = "\n".join(f"- {e}" for e in evidence) or "(no supporting document passages retrieved)"
    return (
        "You are assisting a Government e-Marketplace procurement officer reviewing a bid's "
        "compliance verification results. Write a concise (120-180 word) explanatory paragraph "
        "for the officer. Use ONLY the facts given below -- do not invent registration numbers, "
        "dates, or amounts not present here. State plainly that this is a recommendation, not a "
        "decision.\n\n"
        f"Bid reference: {bid.bid_reference}\n"
        f"Overall compliance score: {float(score.overall_score):.1f}/100\n"
        f"Risk level: {score.risk_level}\n\n"
        f"Concerns raised by the deterministic rules engine:\n{concerns or '(none)'}\n\n"
        f"Relevant passages from the bidder's own submitted documents:\n{evidence_block}\n"
    )


def build_recommendation(db: Session, bid: Bid, score: Score, rule_results: list[RuleResult], actor: User) -> AiRecommendation:
    requirements = db.scalars(
        select(TenderRequirement).where(TenderRequirement.tender_id == bid.tender_id)
    ).all()
    mandatory_by_key = {r.rule_key: r.is_mandatory for r in requirements}

    facts = _build_facts(rule_results, mandatory_by_key)
    decision_hint, confidence = _decision_hint(facts)

    concerns = _concern_rules(facts)
    evidence_snippets: list[str] = []
    citations: list[dict] = []
    for rule in concerns[:3]:
        query = f"{rule.label} {rule.reason}"
        try:
            for chunk in retrieve_evidence(db, bid, query, k=2):
                snippet = chunk.text[:400]
                evidence_snippets.append(f"[{rule.rule_key}, doc {chunk.document_id}, p.{chunk.page}] {snippet}")
                citations.append({
                    "rule_key": rule.rule_key, "document_id": chunk.document_id,
                    "page": chunk.page, "quoted_span": snippet[:200],
                })
        except Exception as exc:  # noqa: BLE001 -- RAG must never block a recommendation
            log.warning("rag_retrieval_failed", extra={"bid_id": bid.id, "error": str(exc)[:200]})

    fixture_key = _fixture_key(bid, rule_results, score.rule_pack_version or "unknown")
    narrative, generation_mode = generate_grounded_text(
        fixture_namespace="recommendations", fixture_key=fixture_key,
        prompt=_llm_prompt(bid, score, facts, evidence_snippets),
    )
    if narrative is None:
        narrative = _template_narrative(bid, score, facts, decision_hint)

    row = db.scalar(select(AiRecommendation).where(AiRecommendation.bid_id == bid.id))
    if row is None:
        row = AiRecommendation(bid_id=bid.id)
        db.add(row)

    row.ai_suggested_decision = decision_hint
    row.confidence = confidence
    row.summary = narrative
    row.key_concerns_json = json.dumps([{"rule_key": r.rule_key, "label": r.label, "reason": r.reason} for r in concerns])
    row.citations_json = json.dumps(citations) if citations else None
    row.model_provider = "anthropic" if generation_mode.startswith("llm") else "template"
    row.model_name = settings.LLM_MODEL if generation_mode.startswith("llm") else "deterministic-template-v1"
    row.generation_mode = generation_mode
    row.rule_pack_version = score.rule_pack_version
    row.generated_at = utcnow()

    db.commit()
    db.refresh(row)

    record_event(
        db, action=AuditAction.RECOMMENDATION_GENERATED, actor=actor, entity_type="bid", entity_id=bid.id,
        bid_id=bid.id, model_version=row.model_name,
        summary=f"Generated AI recommendation ({decision_hint}, {generation_mode}) for bid {bid.bid_reference}.",
        new_value={"ai_suggested_decision": decision_hint, "generation_mode": generation_mode},
    )
    log.info("recommendation_generated", extra={"bid_id": bid.id, "mode": generation_mode, "decision_hint": decision_hint})
    return row
