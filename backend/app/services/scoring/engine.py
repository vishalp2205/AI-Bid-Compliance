"""
Pure scoring math: rule outcomes in, a Score-shaped dict out.

Kept free of any database or ORM dependency so it can be unit tested with
plain constructed inputs. `services/scoring/service.py` is the thin layer
that calls this and persists the result.

Scoring model, in words:
  - NOT_APPLICABLE checks are excluded entirely -- they neither help nor hurt
    a category that a bidder was never meant to be judged on (e.g. MCA21
    company status for a proprietorship).
  - A PASS earns its full weight, a WARN earns half its weight (the check
    surfaced a real concern but not an outright failure), and a FAIL or
    NEEDS_HUMAN_REVIEW earns nothing. An officer's override (RuleResult.
    effective_outcome) is what actually gets scored, not the raw rule
    outcome, so overriding a false positive changes the score.
  - Each of the five ComplianceCategory scores is that category's earned
    weight over its total applicable weight, as a percentage. A category
    with no applicable checks scores 100 -- there is nothing to be
    non-compliant with.
  - The overall score is the categories' scores averaged, weighted by each
    category's total applicable weight, so a tender with five heavily
    weighted statutory checks and one light technical check is not thrown
    off by the technical category alone.
  - The risk level is read off the overall score by threshold, UNLESS at
    least one hard-fail rule (see rules/pack.yaml) is FAILing, in which case
    risk is pinned to CRITICAL regardless of the number -- an active
    debarment is CRITICAL even if every other check passed.
"""

from __future__ import annotations

from dataclasses import dataclass

from app.models.enums import ComplianceCategory, RiskLevel, RuleOutcome

_CREDIT = {
    RuleOutcome.PASS.value: 1.0,
    RuleOutcome.WARN.value: 0.5,
    RuleOutcome.FAIL.value: 0.0,
    RuleOutcome.NEEDS_HUMAN_REVIEW.value: 0.0,
}

_RISK_THRESHOLDS = (
    (85.0, RiskLevel.LOW),
    (65.0, RiskLevel.MEDIUM),
    (40.0, RiskLevel.HIGH),
)


@dataclass
class RuleOutcomeInput:
    """The slice of a RuleResult the scorer actually needs."""

    category: str
    outcome: str          # RuleResult.effective_outcome
    weight: float
    is_hard_fail: bool
    label: str = ""


@dataclass
class ScoreResult:
    overall_score: float
    category_scores: dict[str, float]
    risk_level: str
    risk_override_reason: str | None
    checks_total: int
    checks_passed: int
    checks_failed: int
    checks_needing_review: int


def _category_score(rows: list[RuleOutcomeInput]) -> float:
    applicable = [r for r in rows if r.outcome != RuleOutcome.NOT_APPLICABLE.value]
    total_weight = sum(r.weight for r in applicable)
    if total_weight <= 0:
        return 100.0
    earned = sum(r.weight * _CREDIT.get(r.outcome, 0.0) for r in applicable)
    return round((earned / total_weight) * 100, 2)


def _risk_from_score(score: float) -> RiskLevel:
    for threshold, level in _RISK_THRESHOLDS:
        if score >= threshold:
            return level
    return RiskLevel.CRITICAL


def compute_score(rows: list[RuleOutcomeInput]) -> ScoreResult:
    category_scores: dict[str, float] = {}
    for category in ComplianceCategory:
        category_rows = [r for r in rows if r.category == category.value]
        category_scores[category.value] = _category_score(category_rows)

    weighted_sum = 0.0
    weight_total = 0.0
    for category in ComplianceCategory:
        applicable = [
            r for r in rows
            if r.category == category.value and r.outcome != RuleOutcome.NOT_APPLICABLE.value
        ]
        cat_weight = sum(r.weight for r in applicable)
        weighted_sum += category_scores[category.value] * cat_weight
        weight_total += cat_weight
    overall = round(weighted_sum / weight_total, 2) if weight_total > 0 else 100.0

    risk_level = _risk_from_score(overall)
    risk_override_reason = None
    hard_fails = [
        r for r in rows if r.is_hard_fail and r.outcome == RuleOutcome.FAIL.value
    ]
    if hard_fails:
        risk_level = RiskLevel.CRITICAL
        labels = "; ".join(r.label or r.category for r in hard_fails)
        risk_override_reason = (
            f"Pinned to CRITICAL regardless of the numeric score because of a hard-fail "
            f"check: {labels}."
        )

    applicable_rows = [r for r in rows if r.outcome != RuleOutcome.NOT_APPLICABLE.value]
    return ScoreResult(
        overall_score=overall,
        category_scores=category_scores,
        risk_level=risk_level.value,
        risk_override_reason=risk_override_reason,
        checks_total=len(applicable_rows),
        checks_passed=sum(1 for r in applicable_rows if r.outcome == RuleOutcome.PASS.value),
        checks_failed=sum(1 for r in applicable_rows if r.outcome == RuleOutcome.FAIL.value),
        checks_needing_review=sum(
            1 for r in applicable_rows
            if r.outcome in (RuleOutcome.NEEDS_HUMAN_REVIEW.value, RuleOutcome.WARN.value)
        ),
    )
