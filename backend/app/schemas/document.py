"""Request/response bodies for the document pipeline."""

from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel, Field


class ExtractedFieldOut(BaseModel):
    id: str
    field_key: str
    raw_value: str | None
    normalised_value: str | None
    value_type: str
    confidence: float | None
    needs_review: bool
    page: int | None
    bbox: list[float] | None = None  # [x0, y0, x1, y1] as page-fraction, or null
    quoted_span: str | None
    extractor: str | None

    model_config = {"from_attributes": True}


class BidDocumentOut(BaseModel):
    id: str
    bid_id: str
    original_filename: str
    content_type: str | None
    size_bytes: int
    sha256: str | None
    page_count: int | None
    doc_type: str
    doc_type_confidence: float | None
    doc_type_set_by_officer: bool
    is_scanned: bool
    ocr_applied: bool
    extraction_status: str
    extraction_error: str | None
    created_at: datetime
    fields: list[ExtractedFieldOut] = []

    model_config = {"from_attributes": True}


class DocumentTypeOption(BaseModel):
    value: str
    label: str


class ReclassifyRequest(BaseModel):
    doc_type: str = Field(description="One of the DocumentType enum values.")
