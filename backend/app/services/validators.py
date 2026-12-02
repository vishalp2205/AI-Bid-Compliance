"""
Format validators for Indian statutory identifiers.

These are pure functions with no I/O -- they check *shape and checksum*, which
tells you a number is well-formed, NOT that it exists or is active. Existence
is the job of the Portal Adapter Layer. Keeping the two apart matters: a
well-formed GSTIN that no portal recognises is a very different finding from a
malformed one, and the officer needs to see which it is.
"""

from __future__ import annotations

import re

# --- regular expressions ---------------------------------------------------
PAN_RE = re.compile(r"^[A-Z]{5}[0-9]{4}[A-Z]$")
GSTIN_RE = re.compile(r"^[0-9]{2}[A-Z]{5}[0-9]{4}[A-Z][0-9A-Z]Z[0-9A-Z]$")
UDYAM_RE = re.compile(r"^UDYAM-[A-Z]{2}-[0-9]{2}-[0-9]{7}$")
CIN_RE = re.compile(r"^[LU][0-9]{5}[A-Z]{2}[0-9]{4}[A-Z]{3}[0-9]{6}$")
TAN_RE = re.compile(r"^[A-Z]{4}[0-9]{5}[A-Z]$")

# 4th character of a PAN encodes the holder type.
PAN_ENTITY_TYPES = {
    "A": "Association of Persons",
    "B": "Body of Individuals",
    "C": "Company",
    "F": "Firm / LLP",
    "G": "Government",
    "H": "Hindu Undivided Family",
    "J": "Artificial Juridical Person",
    "L": "Local Authority",
    "P": "Individual / Proprietor",
    "T": "Trust",
}

GSTIN_ALPHABET = "0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZ"


def is_valid_pan(pan: str | None) -> bool:
    return bool(pan) and bool(PAN_RE.match(pan.strip().upper()))


def pan_entity_type(pan: str) -> str | None:
    """Human-readable holder type from the PAN's 4th character."""
    if not is_valid_pan(pan):
        return None
    return PAN_ENTITY_TYPES.get(pan.strip().upper()[3])


def gstin_checksum(first_14: str) -> str:
    """
    Compute the 15th character of a GSTIN.

    Official algorithm: map each character to its index in the base-36
    alphabet, multiply alternately by 1 and 2, fold each product back into a
    single base-36 digit (quotient + remainder), sum, then take the complement
    modulo 36.
    """
    total = 0
    for position, char in enumerate(first_14.upper()):
        value = GSTIN_ALPHABET.index(char)
        factor = 1 if position % 2 == 0 else 2
        product = value * factor
        total += (product // 36) + (product % 36)
    return GSTIN_ALPHABET[(36 - (total % 36)) % 36]


def is_valid_gstin(gstin: str | None) -> bool:
    """Shape + embedded PAN + checksum digit must all agree."""
    if not gstin:
        return False
    g = gstin.strip().upper()
    if not GSTIN_RE.match(g):
        return False
    if not is_valid_pan(g[2:12]):
        return False
    return gstin_checksum(g[:14]) == g[14]


def gstin_state_code(gstin: str) -> str | None:
    return gstin.strip()[:2] if is_valid_gstin(gstin) else None


def is_valid_udyam(number: str | None) -> bool:
    return bool(number) and bool(UDYAM_RE.match(number.strip().upper()))


def is_valid_cin(cin: str | None) -> bool:
    return bool(cin) and bool(CIN_RE.match(cin.strip().upper()))


def pan_matches_gstin(pan: str | None, gstin: str | None) -> bool:
    """
    A GSTIN embeds the holder's PAN at characters 3-12.

    A mismatch here is one of the strongest signals of a document
    inconsistency, so this is used directly by the cross-verification rules.
    """
    if not (is_valid_pan(pan) and is_valid_gstin(gstin)):
        return False
    return pan.strip().upper() == gstin.strip().upper()[2:12]


def normalise_entity_name(name: str) -> str:
    """
    Reduce a company name to a comparable form.

    Portal records and printed certificates disagree constantly on
    "Pvt. Ltd." vs "Private Limited", punctuation and spacing. Normalising
    before comparison avoids raising a mismatch over a full stop.
    """
    n = name.upper()
    replacements = [
        ("PVT.", "PRIVATE"), ("PVT", "PRIVATE"),
        ("LTD.", "LIMITED"), ("LTD", "LIMITED"),
        ("CO.", "COMPANY"), ("&", "AND"),
        ("M/S.", ""), ("M/S", ""),
    ]
    for old, new in replacements:
        n = n.replace(old, new)
    n = re.sub(r"[^A-Z0-9 ]", " ", n)
    return re.sub(r"\s+", " ", n).strip()


def names_match(a: str | None, b: str | None) -> bool:
    if not a or not b:
        return False
    return normalise_entity_name(a) == normalise_entity_name(b)
