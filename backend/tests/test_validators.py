"""
Format validators.

These carry real weight: a malformed identifier and a well-formed identifier
that no portal recognises are different findings, and the officer is shown
different reasons for each.
"""

from __future__ import annotations

import pytest

from app.services.validators import (
    gstin_checksum,
    is_valid_cin,
    is_valid_gstin,
    is_valid_pan,
    is_valid_udyam,
    names_match,
    pan_entity_type,
    pan_matches_gstin,
)
from seeds.seed_data import BIDDERS


@pytest.mark.parametrize("pan,expected", [
    ("AAFCK1234M", True),
    ("AKPPA3456R", True),
    ("aafck1234m", True),    # lower case is accepted; the validator upper-cases first
    ("  AAFCK1234M ", True), # surrounding whitespace is stripped
    ("AAFCK1234", False),    # too short
    ("AAFC01234M", False),   # digit in the alphabetic block
    ("", False),
    (None, False),
])
def test_pan_shape(pan, expected) -> None:
    assert is_valid_pan(pan) is expected


def test_pan_entity_type_reads_the_fourth_character() -> None:
    assert pan_entity_type("AAFCK1234M") == "Company"
    assert pan_entity_type("AKPPA3456R") == "Individual / Proprietor"
    assert pan_entity_type("AAGFP2468N") == "Firm / LLP"


def test_gstin_checksum_is_the_documented_algorithm() -> None:
    base = "33AAFCK1234M1Z"
    assert gstin_checksum(base) == "N"
    assert is_valid_gstin(base + "N")
    assert not is_valid_gstin(base + "A")   # wrong check character


def test_gstin_must_embed_a_valid_pan() -> None:
    assert not is_valid_gstin("33AAFC01234M1ZN")


def test_pan_and_gstin_linkage() -> None:
    assert pan_matches_gstin("AAFCK1234M", "33AAFCK1234M1ZN")
    assert not pan_matches_gstin("AACCV9012L", "33AAFCK1234M1ZN")


@pytest.mark.parametrize("udyam,expected", [
    ("UDYAM-TN-19-0034821", True),
    ("UDYAM-MH-33-0015577", True),
    ("UDYAM-TN-19-34821", False),     # short serial
    ("UDYAM-TN-1-0034821", False),    # short district code
    ("UDYAMTN190034821", False),
])
def test_udyam_shape(udyam, expected) -> None:
    assert is_valid_udyam(udyam) is expected


def test_cin_shape() -> None:
    assert is_valid_cin("U29100TN2015PTC101234")
    assert not is_valid_cin("X29100TN2015PTC101234")
    assert not is_valid_cin("U29100TN2015PTC10123")


def test_name_matching_tolerates_the_usual_abbreviations() -> None:
    assert names_match("Kaveri Process Equipments Pvt. Ltd.",
                       "KAVERI PROCESS EQUIPMENTS PRIVATE LIMITED")
    assert names_match("M/s Adyar Engineering Works", "Adyar Engineering Works")
    assert not names_match("Thamirabarani Valves Private Limited",
                           "Thamirabarani Valves & Controls Private Limited")


def test_every_seeded_identifier_is_format_valid() -> None:
    """
    Guards the demo data itself. If a hand-edited seed value ever becomes
    malformed, this fails loudly rather than producing confusing verdicts
    during the presentation.
    """
    for bidder in BIDDERS:
        name = bidder["legal_name"]
        assert is_valid_pan(bidder["pan"]), f"{name}: bad PAN"
        assert is_valid_gstin(bidder["gstin"]), f"{name}: bad GSTIN"
        assert is_valid_udyam(bidder["udyam_number"]), f"{name}: bad Udyam number"
        assert pan_matches_gstin(bidder["pan"], bidder["gstin"]), f"{name}: PAN/GSTIN mismatch"
        if bidder["cin"]:
            assert is_valid_cin(bidder["cin"]), f"{name}: bad CIN"
