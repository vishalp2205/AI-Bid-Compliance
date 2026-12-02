"""Regex field extraction with page-level provenance."""

from __future__ import annotations

from app.models.enums import DocumentType
from app.services.extraction.field_extractor import (
    extract_fields,
)
from app.services.extraction.pdf_reader import DocumentText, PageText


def _doc(text: str, page_number: int = 1, was_ocr: bool = False) -> DocumentText:
    return DocumentText(
        page_count=1,
        pages=[PageText(page_number=page_number, text=text, was_ocr=was_ocr)],
    )


def test_extracts_a_valid_gstin_with_high_confidence() -> None:
    doc = _doc("Certificate of Registration. GSTIN: 33AAFCK1234M1ZN. Name: M/s. Kaveri Process Equipments Private Limited")
    fields = extract_fields(doc, DocumentType.GST_REGISTRATION)
    by_key = {f.field_key: f for f in fields}

    assert "gstin" in by_key
    assert by_key["gstin"].normalised_value == "33AAFCK1234M1ZN"
    assert by_key["gstin"].confidence >= 0.9
    assert by_key["gstin"].needs_review is False


def test_malformed_gstin_is_not_matched() -> None:
    doc = _doc("GSTIN: not-a-real-gstin")
    fields = extract_fields(doc, DocumentType.GST_REGISTRATION)
    assert not any(f.field_key == "gstin" for f in fields)


def test_extracts_a_valid_pan() -> None:
    doc = _doc("Permanent Account Number: AAFCK1234M. Father's Name: Ramasamy")
    fields = extract_fields(doc, DocumentType.PAN_CARD)
    by_key = {f.field_key: f for f in fields}
    assert by_key["pan"].normalised_value == "AAFCK1234M"
    assert by_key["pan"].needs_review is False


def test_extracts_and_normalises_a_date() -> None:
    doc = _doc("Certificate of Registration. Valid from: 01/07/2017. GSTIN: 33AAFCK1234M1ZN")
    fields = extract_fields(doc, DocumentType.GST_REGISTRATION)
    by_key = {f.field_key: f for f in fields}
    assert by_key["valid_from"].normalised_value == "2017-07-01"


def test_ocr_pages_get_lower_confidence_and_are_flagged() -> None:
    clean = extract_fields(
        _doc("GSTIN: 33AAFCK1234M1ZN", was_ocr=False), DocumentType.GST_REGISTRATION
    )
    ocr = extract_fields(
        _doc("GSTIN: 33AAFCK1234M1ZN", was_ocr=True), DocumentType.GST_REGISTRATION
    )
    clean_gstin = next(f for f in clean if f.field_key == "gstin")
    ocr_gstin = next(f for f in ocr if f.field_key == "gstin")
    assert ocr_gstin.confidence < clean_gstin.confidence


def test_amount_fields_are_always_flagged_for_review() -> None:
    doc = _doc("Order value: Rs. 12,34,567 for the work described below.")
    fields = extract_fields(doc, DocumentType.WORK_ORDER)
    by_key = {f.field_key: f for f in fields}
    assert by_key["order_value_inr"].needs_review is True
    assert by_key["order_value_inr"].normalised_value == "1234567"


def test_first_page_wins_when_a_field_appears_on_multiple_pages() -> None:
    doc = DocumentText(
        page_count=2,
        pages=[
            PageText(page_number=1, text="GSTIN: 33AAFCK1234M1ZN", was_ocr=False),
            PageText(page_number=2, text="GSTIN: 07AAAAA0000A1Z5", was_ocr=False),
        ],
    )
    fields = extract_fields(doc, DocumentType.GST_REGISTRATION)
    gstin = next(f for f in fields if f.field_key == "gstin")
    assert gstin.page == 1
    assert gstin.normalised_value == "33AAFCK1234M1ZN"


def test_unrecognised_doc_type_yields_no_fields() -> None:
    doc = _doc("Some arbitrary document text with no recognisable fields.")
    fields = extract_fields(doc, DocumentType.OTHER)
    assert fields == []


def test_missing_field_is_simply_absent_not_an_error() -> None:
    doc = _doc("This certificate has no GSTIN or dates on it at all.")
    fields = extract_fields(doc, DocumentType.GST_REGISTRATION)
    assert all(f.field_key != "gstin" for f in fields)


def test_local_content_percentage_is_always_flagged_for_review() -> None:
    # Confidence alone would clear the review threshold here, but a
    # percentage claim is deliberately always routed to human review --
    # see the module docstring on _extract_one's local_content_pct branch.
    doc = _doc("Local content: 42% as declared below.")
    fields = extract_fields(doc, DocumentType.LOCAL_CONTENT_DECLARATION)
    pct = next(f for f in fields if f.field_key == "local_content_pct")
    assert pct.normalised_value == "42"
    assert pct.needs_review is True
