"""
Synthetic portal records, keyed by bidder legal name.

This is the one place that knows about the four demo archetypes (clean,
borderline, mismatch, critical) described in seeds/seed_data.py. Everywhere
else -- the adapters, the rules engine -- works only from what a real portal
would actually return, which is the point: swap this file for a real API
client and nothing downstream changes.

A bidder not listed here (i.e. any bidder created through the UI rather than
the seed script) gets purely generic behaviour: VERIFIED if their registration
number is present and format-valid, NOT_APPLICABLE if the field is empty, and
NOT_VERIFIED if it's present but malformed. See adapters.py.
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass
class BidderFixture:
    """Overrides for one bidder. Any field left as None falls back to the
    adapter's generic, format-based logic."""

    # Udyam
    udyam_status: str | None = None          # "verified" | "mismatch" | "not_verified"
    udyam_registered_name: str | None = None  # differs from bidder.legal_name -> a mismatch
    udyam_message: str | None = None

    # GSTN
    gstin_status: str | None = None          # "verified" | "expired" | "not_verified"
    gstin_message: str | None = None
    gst_returns_filed_periods: int | None = None  # out of the last 6

    # BIS
    bis_status: str | None = None            # "verified" | "missing"
    bis_message: str | None = None

    # NSIC
    nsic_status: str | None = None
    nsic_message: str | None = None

    # Debarment -- absence here means "no record found", i.e. clean.
    debarred: bool = False
    debarment_message: str | None = None
    debarment_authority: str | None = None
    debarred_until: str | None = None  # ISO date

    # Financials, used by the (Phase 3) solvency / turnover rules once wired.
    average_turnover_inr: int | None = None
    solvency_certificate_age_months: int | None = None


# Keyed by Bidder.legal_name exactly as written in seeds/seed_data.py.
FIXTURES: dict[str, BidderFixture] = {
    "Kaveri Process Equipments Private Limited": BidderFixture(
        average_turnover_inr=82_000_000,
    ),
    "Nilgiri Industrial Services LLP": BidderFixture(
        average_turnover_inr=61_000_000,
    ),
    "Vaigai Fabricators Private Limited": BidderFixture(
        gstin_status="verified",
        gst_returns_filed_periods=4,  # 2 of the last 6 periods are missing
        gstin_message="GSTR-3B not filed for the two most recent tax periods.",
        average_turnover_inr=62_000_000,  # below the 6.75 crore PQ threshold
        solvency_certificate_age_months=15,
    ),
    "Adyar Engineering Works": BidderFixture(
        nsic_status="verified",
        nsic_message="NSIC registration valid to 30 Jun 2026 -- expires before the bid due date of 31 Aug 2026.",
        solvency_certificate_age_months=15,
        average_turnover_inr=9_000_000,
    ),
    "Thamirabarani Valves Private Limited": BidderFixture(
        udyam_status="mismatch",
        udyam_registered_name="Thamirabarani Valves & Controls Private Limited",
        udyam_message=(
            "The enterprise name on the Udyam record is 'Thamirabarani Valves & Controls "
            "Private Limited'. The bidder's PAN and other submitted documents carry "
            "'Thamirabarani Valves Private Limited'. This is consistent with a name change "
            "on record but has not been confirmed by a supporting document."
        ),
        average_turnover_inr=95_000_000,
    ),
    "Palar Instrumentation Solutions": BidderFixture(
        gstin_status="verified",
        gstin_message="Registered address on the GST record differs from the address on the submitted work orders.",
        average_turnover_inr=58_000_000,
    ),
    "Coromandel Heavy Fabrication Private Limited": BidderFixture(
        debarred=True,
        debarment_authority="Bharat Petroleum Corporation Limited",
        debarred_until="2027-03-31",
        debarment_message=(
            "Active debarment recorded by Bharat Petroleum Corporation Limited, "
            "effective until 31 Mar 2027, for breach of contract on a prior award. "
            "This is a hard fail regardless of any other check."
        ),
        average_turnover_inr=110_000_000,
    ),
    "Sethu Techno Traders": BidderFixture(
        gstin_status="expired",
        gstin_message="GST registration was cancelled on 28 Jun 2026, before the bid due date.",
        bis_status="missing",
        bis_message="The BIS licence number submitted does not match any record in the BIS database.",
        average_turnover_inr=7_500_000,
    ),
}


def fixture_for(legal_name: str) -> BidderFixture:
    return FIXTURES.get(legal_name, BidderFixture())
