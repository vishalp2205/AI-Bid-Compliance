"""Request/response bodies for the Phase 3 compliance API: rules, scoring, and
the AI recommendation engine."""

from __future__ import annotations

import json
from datetime import datetime

from pydantic import BaseModel, field_validator


class RuleResultOut(BaseModel):
    id: str
    rule_key: str
    rule_version: str | None
    category: str
    label: str
    outcome: str
    effective_outcome: str
    reason: str | None
    weight: float
    is_hard_fail: bool
    evidence: list[dict] = []
    override_outcome: str | None
    override_reason: str | None
    overridden_at: datetime | None

    model_config = {"from_attributes": True}

    @field_validator("evidence", mode="before")
    @classmethod
    def _parse_evidence(cls, v):
        if isinstance(v, str):
            try:
                return json.loads(v)
            except ValueError:
                return []
        return v or []


class ScoreOut(BaseModel):
    id: str
    bid_id: str
    overall_score: float
    statutory_score: float
    tender_pq_score: float
    technical_score: float
    financial_instrument_score: float
    integrity_score: float
    risk_level: str
    risk_override_reason: str | None
    checks_total: int
    checks_passed: int
    checks_failed: int
    checks_needing_review: int
    rule_pack_version: str | None
    computed_at: datetime | None

    model_config = {"from_attributes": True}


class RecommendationOut(BaseModel):
    id: str
    bid_id: str
    ai_suggested_decision: str
    confidence: float
    summary: str
    key_concerns: list[dict] = []
    citations: list[dict] = []
    model_provider: str | None
    model_name: str | None
    generation_mode: str
    rule_pack_version: str | None
    generated_at: datetime | None

    model_config = {"from_attributes": True}

    @field_validator("key_concerns", "citations", mode="before")
    @classmethod
    def _parse_json_list(cls, v):
        if isinstance(v, str):
            try:
                return json.loads(v)
            except ValueError:
                return []
        return v or []


class ComplianceDashboardOut(BaseModel):
    bid_id: str
    score: ScoreOut | None
    rule_results: list[RuleResultOut]
    pending_requirements: list[RuleResultOut]
    recommendation: RecommendationOut | None
    rag_backend: str | None = None
