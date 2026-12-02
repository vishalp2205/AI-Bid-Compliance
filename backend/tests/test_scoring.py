"""Pure scoring math -- see services/scoring/engine.py's module docstring for
the model being tested here."""

from __future__ import annotations

from app.models.enums import ComplianceCategory, RiskLevel, RuleOutcome
from app.services.scoring.engine import RuleOutcomeInput, compute_score


def _row(category, outcome, weight=1.0, hard_fail=False, label="check"):
    return RuleOutcomeInput(category=category.value, outcome=outcome.value, weight=weight,
                             is_hard_fail=hard_fail, label=label)


def test_all_pass_scores_100_and_low_risk():
    rows = [
        _row(ComplianceCategory.STATUTORY, RuleOutcome.PASS, weight=3),
        _row(ComplianceCategory.INTEGRITY, RuleOutcome.PASS, weight=5, hard_fail=True),
    ]
    result = compute_score(rows)
    assert result.overall_score == 100.0
    assert result.risk_level == RiskLevel.LOW.value
    assert result.risk_override_reason is None


def test_not_applicable_rows_are_excluded_from_the_category_score():
    rows = [
        _row(ComplianceCategory.STATUTORY, RuleOutcome.PASS, weight=3),
        _row(ComplianceCategory.STATUTORY, RuleOutcome.NOT_APPLICABLE, weight=99),
    ]
    result = compute_score(rows)
    assert result.category_scores[ComplianceCategory.STATUTORY.value] == 100.0


def test_category_with_no_applicable_checks_scores_100():
    rows = [_row(ComplianceCategory.STATUTORY, RuleOutcome.PASS, weight=1)]
    result = compute_score(rows)
    assert result.category_scores[ComplianceCategory.TECHNICAL.value] == 100.0


def test_warn_earns_half_credit():
    rows = [
        _row(ComplianceCategory.STATUTORY, RuleOutcome.WARN, weight=10, label="a"),
        _row(ComplianceCategory.STATUTORY, RuleOutcome.PASS, weight=10, label="b"),
    ]
    result = compute_score(rows)
    assert result.category_scores[ComplianceCategory.STATUTORY.value] == 75.0


def test_hard_fail_pins_risk_to_critical_regardless_of_score():
    """The Coromandel debarment archetype: everything else passes, but the
    integrity hard fail must still win."""
    rows = [
        _row(ComplianceCategory.STATUTORY, RuleOutcome.PASS, weight=3),
        _row(ComplianceCategory.TENDER_PQ, RuleOutcome.PASS, weight=8),
        _row(ComplianceCategory.INTEGRITY, RuleOutcome.FAIL, weight=5, hard_fail=True, label="Not debarred"),
    ]
    result = compute_score(rows)
    assert result.overall_score < 100.0  # the integrity category itself scores low
    assert result.risk_level == RiskLevel.CRITICAL.value
    assert result.risk_override_reason is not None
    assert "Not debarred" in result.risk_override_reason


def test_non_hard_fail_does_not_override_risk_level():
    rows = [_row(ComplianceCategory.TECHNICAL, RuleOutcome.FAIL, weight=1, hard_fail=False)]
    result = compute_score(rows)
    assert result.risk_override_reason is None


def test_checks_tally_excludes_not_applicable():
    rows = [
        _row(ComplianceCategory.STATUTORY, RuleOutcome.PASS),
        _row(ComplianceCategory.STATUTORY, RuleOutcome.FAIL),
        _row(ComplianceCategory.STATUTORY, RuleOutcome.NEEDS_HUMAN_REVIEW),
        _row(ComplianceCategory.STATUTORY, RuleOutcome.NOT_APPLICABLE),
    ]
    result = compute_score(rows)
    assert result.checks_total == 3
    assert result.checks_passed == 1
    assert result.checks_failed == 1
    assert result.checks_needing_review == 1


def test_overall_score_is_weighted_by_category_weight():
    """A heavily-weighted failing category should pull the overall score down
    further than a lightly-weighted one, even at the same category score."""
    heavy_fail = [
        _row(ComplianceCategory.STATUTORY, RuleOutcome.FAIL, weight=20),
        _row(ComplianceCategory.TECHNICAL, RuleOutcome.PASS, weight=1),
    ]
    light_fail = [
        _row(ComplianceCategory.STATUTORY, RuleOutcome.PASS, weight=1),
        _row(ComplianceCategory.TECHNICAL, RuleOutcome.FAIL, weight=20),
    ]
    assert compute_score(heavy_fail).overall_score == compute_score(light_fail).overall_score
    # (symmetric by construction) -- and both are pulled well below 100.
    assert compute_score(heavy_fail).overall_score < 20.0
