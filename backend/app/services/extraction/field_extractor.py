"""
Regex field extraction with page-level provenance.

Every match records which page it came from and the exact substring matched
(`quoted_span`), so the caller can look up a bounding box with
`pdf_reader.search_for_span` and the officer can see precisely where a value
came from. A field extracted from an OCR'd page is marked lower-confidence
than one from native PDF text, because OCR introduces character-level noise
that a format check can miss.

Which fields are looked for depends on the document's classified type --
there is no point searching a balance sheet for a GSTIN pattern, and doing so
only invites a false positive.
"""

from __future__ import annotations

import re
from dataclasses import dataclass

from app.models.enums import DocumentType
from app.services.extraction.pdf_reader import DocumentText
from app.services.validators import (
    is_valid_cin,
    is_valid_gstin,
    is_valid_pan,
    is_valid_udyam,
)

# Needs_human_review is forced below this confidence, regardless of doc type.
CONFIDENCE_REVIEW_THRESHOLD = 0.55

_PAN_RE = re.compile(r"\b[A-Z]{5}[0-9]{4}[A-Z]\b")
_GSTIN_RE = re.compile(r"\b[0-9]{2}[A-Z]{5}[0-9]{4}[A-Z][0-9A-Z]Z[0-9A-Z]\b")
_UDYAM_RE = re.compile(r"\bUDYAM-[A-Z]{2}-[0-9]{2}-[0-9]{7}\b")
_CIN_RE = re.compile(r"\b[LU][0-9]{5}[A-Z]{2}[0-9]{4}[A-Z]{3}[0-9]{6}\b")

# dd/mm/yyyy, dd-mm-yyyy or dd.mm.yyyy -- the formats Indian certificates use.
_DATE_RE = re.compile(r"\b([0-3]?\d)[./-]([01]?\d)[./-](\d{4})\b")

# Rs. 12,34,567 / ₹ 1,23,45,678 / INR 500000 -- tolerant of the Indian
# lakh/crore comma grouping as well as the plain international one.
_AMOUNT_RE = re.compile(
    r"(?:₹|Rs\.?|INR)\s?([0-9](?:[0-9,]*[0-9])?)(?:\.\d{1,2})?", re.IGNORECASE
)

# Which field(s) this document type is expected to carry, and how to find
# each one. "generic" patterns run for every type that lists them.
_FIELD_PLAN: dict[DocumentType, list[str]] = {
    DocumentType.UDYAM_CERTIFICATE: ["udyam_number", "enterprise_name", "valid_from"],
    DocumentType.GST_REGISTRATION: ["gstin", "legal_name", "valid_from"],
    DocumentType.GST_RETURN: ["gstin", "filing_date"],
    DocumentType.PAN_CARD: ["pan", "holder_name"],
    DocumentType.INCOME_TAX_RETURN: ["pan", "filing_date"],
    DocumentType.INCORPORATION_CERTIFICATE: ["cin", "incorporation_date"],
    DocumentType.EPFO_CERTIFICATE: ["establishment_code"],
    DocumentType.ESIC_CERTIFICATE: ["esic_code"],
    DocumentType.BIS_CERTIFICATE: ["licence_valid_to"],
    DocumentType.SOLVENCY_CERTIFICATE: ["solvency_amount_inr", "certificate_date"],
    DocumentType.BALANCE_SHEET: ["turnover_inr"],
    DocumentType.WORK_ORDER: ["order_value_inr", "order_date"],
    DocumentType.EMD_INSTRUMENT: ["emd_amount_inr"],
    DocumentType.LOCAL_CONTENT_DECLARATION: ["local_content_pct"],
}

_LOCAL_CONTENT_RE = re.compile(r"\b([0-9]{1,3}(?:\.[0-9]+)?)\s?%")
_NAME_LINE_RE = re.compile(r"(?:M/s\.?|Name\s*[:\-])\s*([A-Z][A-Za-z0-9&.,'\- ]{4,80})")


@dataclass
class FieldResult:
    field_key: str
    raw_value: str
    normalised_value: str
    value_type: str
    confidence: float
    page: int
    quoted_span: str
    needs_review: bool
    extractor: str = "regex"


def _find_first(pattern: re.Pattern, text: str) -> re.Match | None:
    return pattern.search(text)


def _extract_one(field_key: str, page_number: int, text: str, was_ocr: bool) -> FieldResult | None:
    base_confidence = 0.65 if was_ocr else 0.9

    if field_key in ("pan", "holder_name") and field_key == "pan":
        m = _find_first(_PAN_RE, text)
        if not m:
            return None
        value = m.group(0)
        confidence = 0.97 if is_valid_pan(value) and not was_ocr else base_confidence
        return FieldResult("pan", value, value, "pan", confidence, page_number, value,
                            confidence < CONFIDENCE_REVIEW_THRESHOLD)

    if field_key == "gstin":
        m = _find_first(_GSTIN_RE, text)
        if not m:
            return None
        value = m.group(0)
        confidence = 0.97 if is_valid_gstin(value) and not was_ocr else base_confidence
        return FieldResult("gstin", value, value, "gstin", confidence, page_number, value,
                            confidence < CONFIDENCE_REVIEW_THRESHOLD)

    if field_key == "udyam_number":
        m = _find_first(_UDYAM_RE, text)
        if not m:
            return None
        value = m.group(0)
        confidence = 0.97 if is_valid_udyam(value) and not was_ocr else base_confidence
        return FieldResult("udyam_number", value, value, "udyam", confidence, page_number, value,
                            confidence < CONFIDENCE_REVIEW_THRESHOLD)

    if field_key == "cin":
        m = _find_first(_CIN_RE, text)
        if not m:
            return None
        value = m.group(0)
        confidence = 0.97 if is_valid_cin(value) and not was_ocr else base_confidence
        return FieldResult("cin", value, value, "cin", confidence, page_number, value,
                            confidence < CONFIDENCE_REVIEW_THRESHOLD)

    if field_key in ("valid_from", "filing_date", "incorporation_date", "order_date", "certificate_date"):
        m = _find_first(_DATE_RE, text)
        if not m:
            return None
        day, month, year = m.groups()
        try:
            normalised = f"{int(year):04d}-{int(month):02d}-{int(day):02d}"
        except ValueError:
            return None
        return FieldResult(field_key, m.group(0), normalised, "date", base_confidence,
                            page_number, m.group(0), base_confidence < CONFIDENCE_REVIEW_THRESHOLD)

    if field_key == "licence_valid_to":
        # Look specifically near the word "valid" to avoid picking up an
        # unrelated date elsewhere on a certificate with several dates on it.
        window = re.search(r"valid[^.\n]{0,40}?" + _DATE_RE.pattern, text, re.IGNORECASE)
        m = window or _find_first(_DATE_RE, text)
        if not m:
            return None
        groups = m.groups()[-3:]
        day, month, year = groups
        try:
            normalised = f"{int(year):04d}-{int(month):02d}-{int(day):02d}"
        except ValueError:
            return None
        return FieldResult("licence_valid_to", m.group(0), normalised, "date", base_confidence,
                            page_number, m.group(0), base_confidence < CONFIDENCE_REVIEW_THRESHOLD)

    if field_key in ("solvency_amount_inr", "turnover_inr", "order_value_inr", "emd_amount_inr"):
        m = _find_first(_AMOUNT_RE, text)
        if not m:
            return None
        digits = m.group(1).replace(",", "")
        if not digits.isdigit():
            return None
        confidence = base_confidence - 0.15  # amounts are the noisiest pattern here
        return FieldResult(field_key, m.group(0), digits, "amount_inr", max(confidence, 0.3),
                            page_number, m.group(0), True)  # always reviewed -- see module docstring

    if field_key == "local_content_pct":
        m = _find_first(_LOCAL_CONTENT_RE, text)
        if not m:
            return None
        return FieldResult("local_content_pct", m.group(0), m.group(1), "percentage",
                            base_confidence - 0.1, page_number, m.group(0), True)

    if field_key in ("enterprise_name", "legal_name", "holder_name"):
        m = _find_first(_NAME_LINE_RE, text)
        if not m:
            return None
        value = m.group(1).strip()
        return FieldResult(field_key, value, value, "string", base_confidence - 0.1,
                            page_number, value, True)

    if field_key in ("establishment_code", "esic_code"):
        m = re.search(r"\b[A-Z]{2,5}[0-9]{6,15}\b", text)
        if not m:
            return None
        return FieldResult(field_key, m.group(0), m.group(0), "string", base_confidence - 0.2,
                            page_number, m.group(0), True)

    return None


def extract_fields(document: DocumentText, doc_type: DocumentType) -> list[FieldResult]:
    """
    Walk every page and every field this document type is expected to carry.
    The first page a field is found on wins -- certificates rarely repeat
    their key value, and taking the first hit avoids a signature or a
    photocopy stamp on a later page being mistaken for the real value.
    """
    wanted = _FIELD_PLAN.get(doc_type, [])
    if not wanted:
        return []

    found: dict[str, FieldResult] = {}
    for page in document.pages:
        for field_key in wanted:
            if field_key in found:
                continue
            result = _extract_one(field_key, page.page_number, page.text, page.was_ocr)
            if result:
                found[field_key] = result

    return list(found.values())
