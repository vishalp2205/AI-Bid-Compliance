"""Request/response bodies for Phase 4: officer decisions and rule overrides."""

from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel, field_validator

from app.models.enums import DecisionType, RuleOutcome
from app.schemas.compliance import RuleResultOut, ScoreOut


class DecisionIn(BaseModel):
    decision: str
    reason: str

    @field_validator("decision")
    @classmethod
    def _valid_decision(cls, v: str) -> str:
        allowed = {d.value for d in DecisionType}
        if v not in allowed:
            raise ValueError(f"decision must be one of {sorted(allowed)}")
        return v

    @field_validator("reason")
    @classmethod
    def _reason_not_blank(cls, v: str) -> str:
        if not v or not v.strip():
            raise ValueError("A reason is required to record a decision.")
        return v.strip()


class BidDecisionOut(BaseModel):
    bid_id: str
    stage: str
    decision: str | None
    decision_reason: str | None
    decided_at: datetime | None
    decided_by_id: str | None

    model_config = {"from_attributes": True}


class RuleOverrideIn(BaseModel):
    outcome: str
    reason: str

    @field_validator("outcome")
    @classmethod
    def _valid_outcome(cls, v: str) -> str:
        allowed = {o.value for o in RuleOutcome}
        if v not in allowed:
            raise ValueError(f"outcome must be one of {sorted(allowed)}")
        return v

    @field_validator("reason")
    @classmethod
    def _reason_not_blank(cls, v: str) -> str:
        if not v or not v.strip():
            raise ValueError("A reason is required to override a check.")
        return v.strip()


class OverrideOut(BaseModel):
    rule_result: RuleResultOut
    score: ScoreOut
