"""
Orchestrates one document through classification, text extraction and field
extraction, and writes the results onto the BidDocument / ExtractedField
rows. This is the one place that touches the database for the extraction
step, so the classifier and extractor above stay pure functions that are
trivial to unit test.
"""

from __future__ import annotations

from sqlalchemy.orm import Session

from app.core.logging import get_logger
from app.models.document import BidDocument, ExtractedField
from app.models.enums import DocumentType
from app.services.extraction import pdf_reader
from app.services.extraction.classifier import classify
from app.services.extraction.field_extractor import extract_fields

log = get_logger(__name__)


def run_extraction(db: Session, document: BidDocument) -> BidDocument:
    """
    Classify the document (unless an officer already pinned its type),
    extract its text, extract its fields, and persist everything. Never
    raises for an ordinary extraction problem -- a corrupt or unreadable PDF
    is recorded on the row as `extraction_error` so the officer sees why a
    document has no fields, rather than the request failing.
    """
    absolute_path = document.stored_path if hasattr(document, "stored_path") else None
    # stored_path is a convenience the router attaches before calling this;
    # see documents.py. Kept off the model because the model only needs the
    # relative path -- the absolute path depends on this machine's STORAGE_DIR.

    try:
        text_doc = pdf_reader.extract_text(str(absolute_path))
    except Exception as exc:  # noqa: BLE001
        log.warning("extraction_failed", extra={"document_id": document.id, "error": str(exc)[:300]})
        document.extraction_status = "failed"
        document.extraction_error = f"Could not read this file as a PDF: {exc}"
        db.add(document)
        db.commit()
        db.refresh(document)
        return document

    document.page_count = text_doc.page_count
    document.is_scanned = text_doc.is_scanned
    document.ocr_applied = any(p.was_ocr for p in text_doc.pages)

    if not document.doc_type_set_by_officer:
        result = classify(text_doc.full_text)
        document.doc_type = result.doc_type.value
        document.doc_type_confidence = result.confidence

    # Replace this document's extracted fields wholesale -- extraction is
    # derived data, safe to recompute every time (e.g. after a reclassify).
    for existing in list(document.fields):
        db.delete(existing)

    doc_type = DocumentType(document.doc_type)
    field_results = extract_fields(text_doc, doc_type)

    for result in field_results:
        bbox = None
        page = next((p for p in text_doc.pages if p.page_number == result.page), None)
        if page and not page.was_ocr:
            bbox = pdf_reader.search_for_span(str(absolute_path), result.page, result.quoted_span)

        row = ExtractedField(
            document_id=document.id,
            bid_id=document.bid_id,
            field_key=result.field_key,
            raw_value=result.raw_value,
            normalised_value=result.normalised_value,
            value_type=result.value_type,
            confidence=result.confidence,
            needs_review=result.needs_review,
            page=result.page,
            quoted_span=result.quoted_span,
            extractor=result.extractor if not page or not page.was_ocr else "ocr",
        )
        if bbox:
            row.bbox_x0, row.bbox_y0, row.bbox_x1, row.bbox_y1 = bbox
        db.add(row)

    document.extraction_status = "complete"
    document.extraction_error = None
    db.add(document)
    db.commit()
    db.refresh(document)
    return document
