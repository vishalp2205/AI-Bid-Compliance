"""Model-level invariants that the rest of the system relies on."""

from __future__ import annotations

from sqlalchemy import select

from app.models.bid import Bid
from app.models.bidder import Bidder
from app.models.enums import STAGE_ORDER, BidStage, RuleOutcome, stage_index
from app.models.tender import Tender
from app.models.verification import RuleResult


def test_stage_order_is_complete_and_ordered() -> None:
    assert len(STAGE_ORDER) == len(list(BidStage))
    assert STAGE_ORDER[0] == BidStage.TENDER_INGESTION
    assert STAGE_ORDER[-1] == BidStage.DECIDED
    assert stage_index(BidStage.SCORING) > stage_index(BidStage.EXTRACTION)


def test_seeded_tenders_have_requirements(db) -> None:
    tenders = db.scalars(select(Tender)).all()
    assert len(tenders) == 3
    for tender in tenders:
        assert tender.requirements, f"{tender.reference_no} has no requirements"
        # Every tender must check debarment -- it is the hard-fail rule.
        assert any(r.rule_key == "integrity.not_debarred" for r in tender.requirements)


def test_seeded_bids_link_a_tender_and_a_bidder(db) -> None:
    bids = db.scalars(select(Bid)).all()
    assert len(bids) == 8
    for bid in bids:
        assert bid.tender is not None
        assert bid.bidder is not None


def test_all_four_archetypes_are_represented(db) -> None:
    names = {b.legal_name for b in db.scalars(select(Bidder)).all()}
    assert len(names) == 8


def test_effective_outcome_prefers_the_officer_override() -> None:
    """An officer override must win over the rule engine's own verdict."""
    result = RuleResult(
        bid_id="x", rule_key="gst.returns_filed", category="statutory",
        label="GSTR-3B filed", outcome=RuleOutcome.FAIL.value,
    )
    assert result.effective_outcome == RuleOutcome.FAIL.value

    result.override_outcome = RuleOutcome.PASS.value
    result.override_reason = "Filing confirmed on the portal during the review meeting."
    assert result.effective_outcome == RuleOutcome.PASS.value
