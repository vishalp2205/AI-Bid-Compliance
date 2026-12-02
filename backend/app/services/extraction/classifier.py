"""
Document classification.

Heuristic, not learned: each DocumentType has a set of characteristic
phrases, and a document is scored against every type by how many of its
phrases appear in the extracted text. This is deliberately simple and
auditable -- an officer can read this file and understand exactly why a file
was classified as it was, which a trained model would not offer without a
lot more infrastructure than a hackathon prototype can carry.

A document below CONFIDENCE_FLOOR is classified UNKNOWN and flagged for
manual tagging rather than forced into the closest guess.
"""

from __future__ import annotations

import re
from dataclasses import dataclass

from app.models.enums import DocumentType

CONFIDENCE_FLOOR = 0.35

# Each type's phrase list is ordered roughly strongest-signal-first, but all
# phrases are weighted equally -- simplicity over a hand-tuned scoring model.
_SIGNATURES: dict[DocumentType, list[str]] = {
    DocumentType.UDYAM_CERTIFICATE: [
        "udyam registration certificate", "udyam registration number",
        "ministry of micro, small and medium enterprises", "udyam-",
        "enterprise type", "major activity",
    ],
    DocumentType.GST_REGISTRATION: [
        "certificate of registration", "goods and services tax", "gstin",
        "registration certificate", "form gst reg",
    ],
    DocumentType.GST_RETURN: [
        "form gstr-3b", "gstr-3b", "summary of outward supplies", "tax period",
        "arn", "acknowledgement reference number",
    ],
    DocumentType.PAN_CARD: [
        "income tax department", "permanent account number", "govt. of india",
        "father's name", "date of birth",
    ],
    DocumentType.INCOME_TAX_RETURN: [
        "income tax return", "acknowledgement number", "assessment year",
        "gross total income", "itr-",
    ],
    DocumentType.INCORPORATION_CERTIFICATE: [
        "certificate of incorporation", "corporate identity number",
        "registrar of companies", "under the companies act",
    ],
    DocumentType.EPFO_CERTIFICATE: [
        "employees' provident fund", "establishment code", "epfo",
        "provident fund organisation",
    ],
    DocumentType.ESIC_CERTIFICATE: [
        "employees' state insurance", "esic", "esi corporation",
        "registration under esi act",
    ],
    DocumentType.STARTUP_INDIA_CERTIFICATE: [
        "startup india", "dpiit", "department for promotion of industry",
        "certificate of recognition",
    ],
    DocumentType.NSIC_CERTIFICATE: [
        "national small industries corporation", "nsic", "single point registration",
    ],
    DocumentType.OEM_AUTHORIZATION: [
        "authorised dealer", "authorized dealer", "manufacturer authorisation",
        "oem authorisation", "we hereby authorise", "letter of authorisation",
    ],
    DocumentType.BIS_CERTIFICATE: [
        "bureau of indian standards", "bis license", "bis licence",
        "standard mark", "is 4503", "is 15298",
    ],
    DocumentType.TEST_REPORT: [
        "test report", "nabl accredited", "test certificate",
        "material test certificate", "laboratory report",
    ],
    DocumentType.LOCAL_CONTENT_DECLARATION: [
        "local content", "make in india", "self-certification", "domestic value addition",
    ],
    DocumentType.BALANCE_SHEET: [
        "balance sheet", "statement of assets and liabilities", "profit and loss",
        "auditor's report", "schedule iii",
    ],
    DocumentType.SOLVENCY_CERTIFICATE: [
        "solvency certificate", "banker's certificate", "net worth of",
        "this is to certify that", "is solvent",
    ],
    DocumentType.WORK_ORDER: [
        "work order", "purchase order", "letter of award", "loa no",
        "order value", "scope of work",
    ],
    DocumentType.COMPLETION_CERTIFICATE: [
        "completion certificate", "satisfactorily completed", "work completion",
        "performance certificate",
    ],
    DocumentType.EMD_INSTRUMENT: [
        "earnest money deposit", "emd", "bank guarantee", "demand draft",
    ],
    DocumentType.EMD_EXEMPTION_PROOF: [
        "emd exemption", "exempted from payment of emd", "msme exemption",
    ],
    DocumentType.DECLARATION_NON_BLACKLISTING: [
        "not blacklisted", "not debarred", "self-declaration",
        "declaration regarding blacklisting",
    ],
    DocumentType.TENDER_DOCUMENT: [
        "notice inviting tender", "invitation for bid", "bid document",
        "instructions to bidders", "tender no",
    ],
}


@dataclass
class ClassificationResult:
    doc_type: DocumentType
    confidence: float
    matched_phrases: list[str]


def classify(text: str) -> ClassificationResult:
    """Score `text` against every known signature and return the best match."""
    normalised = re.sub(r"\s+", " ", text.lower())

    best_type = DocumentType.UNKNOWN
    best_score = 0.0
    best_matches: list[str] = []

    for doc_type, phrases in _SIGNATURES.items():
        matched = [p for p in phrases if p in normalised]
        if not matched:
            continue
        # Score is the fraction of that type's signature phrases present,
        # so a short, unambiguous certificate can still score confidently.
        score = len(matched) / len(phrases)
        if score > best_score:
            best_type, best_score, best_matches = doc_type, score, matched

    if best_score < CONFIDENCE_FLOOR:
        return ClassificationResult(DocumentType.UNKNOWN, round(best_score, 3), best_matches)

    return ClassificationResult(best_type, round(min(best_score * 1.6, 0.99), 3), best_matches)
