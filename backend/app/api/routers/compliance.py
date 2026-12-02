"""
Phase 3: run the deterministic rules engine + scoring, generate the AI
recommendation, and read back the combined Compliance Dashboard for a bid.

Evaluation and recommendation are two separate write endpoints on purpose --
evaluation is cheap and deterministic and an officer may re-run it often (say,
after uploading one more document); the recommendation step may make a paid
LLM call, so it is not re-run implicitly as a side effect of evaluation.
"""

from __future__ import annotations

import json

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.deps import get_current_user, require_officer
from app.db.session import get_db
from app.models.bid import Bid, Score
from app.models.recommendation import AiRecommendation
from app.models.user import User
from app.models.verification import RuleResult
from app.schemas.compliance import (
    ComplianceDashboardOut,
    RecommendationOut,
    RuleResultOut,
    ScoreOut,
)
from app.services.rag.service import backend_name
from app.services.recommendation.engine import build_recommendation
from app.services.rules.engine import load_rule_pack
from app.services.scoring.service import evaluate_bid_compliance, pending_requirements

router = APIRouter(tags=["compliance"])


def _get_bid_or_404(db: Session, bid_id: str) -> Bid:
    bid = db.get(Bid, bid_id)
    if bid is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, f"No bid with id {bid_id}.")
    return bid


def _rule_result_out(row: RuleResult) -> RuleResultOut:
    return RuleResultOut(
        id=row.id, rule_key=row.rule_key, rule_version=row.rule_version, category=row.category,
        label=row.label, outcome=row.outcome, effective_outcome=row.effective_outcome, reason=row.reason,
        weight=float(row.weight), is_hard_fail=row.is_hard_fail,
        evidence=json.loads(row.evidence_json) if row.evidence_json else [],
        override_outcome=row.override_outcome, override_reason=row.override_reason,
        overridden_at=row.overridden_at,
    )


def _recommendation_out(row: AiRecommendation) -> RecommendationOut:
    return RecommendationOut(
        id=row.id, bid_id=row.bid_id, ai_suggested_decision=row.ai_suggested_decision,
        confidence=float(row.confidence), summary=row.summary,
        key_concerns=json.loads(row.key_concerns_json) if row.key_concerns_json else [],
        citations=json.loads(row.citations_json) if row.citations_json else [],
        model_provider=row.model_provider, model_name=row.model_name,
        generation_mode=row.generation_mode, rule_pack_version=row.rule_pack_version,
        generated_at=row.generated_at,
    )


@router.post(
    "/bids/{bid_id}/compliance/evaluate",
    response_model=ComplianceDashboardOut,
    summary="Run the deterministic rules engine and compute the compliance score",
)
def evaluate_compliance(
    bid_id: str, db: Session = Depends(get_db), user: User = Depends(require_officer),
) -> ComplianceDashboardOut:
    bid = _get_bid_or_404(db, bid_id)
    rule_results, score = evaluate_bid_compliance(db, bid, user)
    recommendation = db.scalar(select(AiRecommendation).where(AiRecommendation.bid_id == bid.id))

    return ComplianceDashboardOut(
        bid_id=bid.id,
        score=ScoreOut.model_validate(score, from_attributes=True),
        rule_results=[_rule_result_out(r) for r in rule_results],
        pending_requirements=[_rule_result_out(r) for r in pending_requirements(rule_results)],
        recommendation=_recommendation_out(recommendation) if recommendation else None,
    )


@router.post(
    "/bids/{bid_id}/compliance/recommendation",
    response_model=RecommendationOut,
    summary="Generate (or regenerate) the AI recommendation for this bid",
)
def generate_recommendation(
    bid_id: str, db: Session = Depends(get_db), user: User = Depends(require_officer),
) -> RecommendationOut:
    bid = _get_bid_or_404(db, bid_id)
    score = db.scalar(select(Score).where(Score.bid_id == bid.id))
    if score is None:
        raise HTTPException(
            status.HTTP_409_CONFLICT,
            "Run compliance evaluation for this bid before requesting an AI recommendation.",
        )
    rule_results = db.scalars(select(RuleResult).where(RuleResult.bid_id == bid.id)).all()
    recommendation = build_recommendation(db, bid, score, rule_results, user)
    return _recommendation_out(recommendation)


@router.get(
    "/bids/{bid_id}/compliance",
    response_model=ComplianceDashboardOut,
    summary="The combined compliance dashboard payload for one bid",
)
def get_compliance_dashboard(
    bid_id: str, db: Session = Depends(get_db), _: User = Depends(get_current_user),
) -> ComplianceDashboardOut:
    bid = _get_bid_or_404(db, bid_id)
    score = db.scalar(select(Score).where(Score.bid_id == bid.id))
    rule_results = db.scalars(
        select(RuleResult).where(RuleResult.bid_id == bid.id).order_by(RuleResult.category, RuleResult.label)
    ).all()
    recommendation = db.scalar(select(AiRecommendation).where(AiRecommendation.bid_id == bid.id))

    return ComplianceDashboardOut(
        bid_id=bid.id,
        score=ScoreOut.model_validate(score, from_attributes=True) if score else None,
        rule_results=[_rule_result_out(r) for r in rule_results],
        pending_requirements=[_rule_result_out(r) for r in pending_requirements(rule_results)],
        recommendation=_recommendation_out(recommendation) if recommendation else None,
        rag_backend=backend_name() if rule_results else None,
    )


@router.get("/rules/pack", summary="Read-only view of the deterministic rule pack")
def get_rule_pack(_: User = Depends(get_current_user)) -> dict:
    return load_rule_pack()
