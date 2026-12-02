"""Heuristic document classification."""

from __future__ import annotations

from app.models.enums import DocumentType
from app.services.extraction.classifier import CONFIDENCE_FLOOR, classify


def test_classifies_a_gst_registration_certificate() -> None:
    text = """
    CERTIFICATE OF REGISTRATION
    Government of India, Goods and Services Tax
    GSTIN: 33AAFCK1234M1ZN
    Form GST REG-06
    """
    result = classify(text)
    assert result.doc_type == DocumentType.GST_REGISTRATION
    assert result.confidence >= CONFIDENCE_FLOOR


def test_classifies_a_pan_card() -> None:
    text = """
    INCOME TAX DEPARTMENT
    GOVT. OF INDIA
    Permanent Account Number Card
    Father's Name: RAMASAMY
    Date of Birth: 01/01/1980
    """
    result = classify(text)
    assert result.doc_type == DocumentType.PAN_CARD


def test_classifies_a_udyam_certificate() -> None:
    text = """
    UDYAM REGISTRATION CERTIFICATE
    Ministry of Micro, Small and Medium Enterprises
    Udyam Registration Number: UDYAM-TN-01-1234567
    Enterprise Type: Micro
    Major Activity: Manufacturing
    """
    result = classify(text)
    assert result.doc_type == DocumentType.UDYAM_CERTIFICATE


def test_distinguishes_gst_registration_from_gst_return() -> None:
    reg = classify("Certificate of Registration. GSTIN issued under Form GST REG-06.")
    ret = classify("Form GSTR-3B. Summary of outward supplies. Tax period: July 2026. ARN: AA0123456")
    assert reg.doc_type == DocumentType.GST_REGISTRATION
    assert ret.doc_type == DocumentType.GST_RETURN


def test_unrelated_text_is_unknown() -> None:
    result = classify("The quick brown fox jumps over the lazy dog.")
    assert result.doc_type == DocumentType.UNKNOWN
    assert result.confidence < CONFIDENCE_FLOOR


def test_empty_text_is_unknown() -> None:
    result = classify("")
    assert result.doc_type == DocumentType.UNKNOWN


def test_classification_is_case_and_whitespace_insensitive() -> None:
    text = "CeRtIfIcAtE   oF\n\nRegistration\t\tGSTIN   Form GST REG-06"
    result = classify(text)
    assert result.doc_type == DocumentType.GST_REGISTRATION


def test_confidence_never_exceeds_point_nine_nine() -> None:
    # Every signature phrase present -- would blow past 1.0 without the cap.
    text = " ".join(
        [
            "certificate of registration", "goods and services tax", "gstin",
            "registration certificate", "form gst reg",
        ]
    )
    result = classify(text)
    assert result.confidence <= 0.99
