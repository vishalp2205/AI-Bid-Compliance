"""
Uploaded files and the fields extracted from them.

Every ExtractedField carries page + bounding box provenance so the officer can
be shown the exact place on the exact page that a value came from. When the
quoted span cannot be located on the page (common with OCR'd scans) the bbox
is left null and the UI falls back to highlighting the whole page rather than
drawing a box in the wrong place.
"""

from __future__ import annotations

from sqlalchemy import Boolean, ForeignKey, Integer, Numeric, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, TimestampMixin, UUIDPrimaryKeyMixin
from app.models.enums import DocumentType


class BidDocument(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "bid_documents"

    bid_id: Mapped[str] = mapped_column(ForeignKey("bids.id", ondelete="CASCADE"), index=True)

    original_filename: Mapped[str] = mapped_column(String(500), nullable=False)
    stored_filename: Mapped[str] = mapped_column(String(500), nullable=False)
    # Path relative to STORAGE_DIR, e.g. "<bid_id>/<uuid>.pdf" -- never the
    # sanitised original filename, which only appears in original_filename
    # above and is never used to build a path (see services/storage.py).
    content_type: Mapped[str | None] = mapped_column(String(120))
    size_bytes: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    sha256: Mapped[str | None] = mapped_column(String(64), index=True)
    page_count: Mapped[int | None] = mapped_column(Integer)

    doc_type: Mapped[str] = mapped_column(String(64), default=DocumentType.UNKNOWN.value, nullable=False)
    doc_type_confidence: Mapped[float | None] = mapped_column(Numeric(4, 3))
    doc_type_set_by_officer: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)

    is_scanned: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    ocr_applied: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    extraction_status: Mapped[str] = mapped_column(String(32), default="pending", nullable=False)
    extraction_error: Mapped[str | None] = mapped_column(Text)

    bid: Mapped[Bid] = relationship(back_populates="documents")           # noqa: F821
    fields: Mapped[list[ExtractedField]] = relationship(
        back_populates="document", cascade="all, delete-orphan"
    )


class ExtractedField(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "extracted_fields"

    document_id: Mapped[str] = mapped_column(
        ForeignKey("bid_documents.id", ondelete="CASCADE"), index=True
    )
    bid_id: Mapped[str] = mapped_column(ForeignKey("bids.id", ondelete="CASCADE"), index=True)

    field_key: Mapped[str] = mapped_column(String(120), index=True, nullable=False)  # e.g. "gstin"
    raw_value: Mapped[str | None] = mapped_column(Text)
    normalised_value: Mapped[str | None] = mapped_column(Text)
    value_type: Mapped[str] = mapped_column(String(32), default="string", nullable=False)

    confidence: Mapped[float | None] = mapped_column(Numeric(4, 3))
    # Below the configured threshold the field is not trusted and the check it
    # feeds becomes NEEDS_HUMAN_REVIEW instead of being guessed.
    needs_review: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)

    # --- provenance -------------------------------------------------------
    page: Mapped[int | None] = mapped_column(Integer)
    bbox_x0: Mapped[float | None] = mapped_column(Numeric(10, 3))
    bbox_y0: Mapped[float | None] = mapped_column(Numeric(10, 3))
    bbox_x1: Mapped[float | None] = mapped_column(Numeric(10, 3))
    bbox_y1: Mapped[float | None] = mapped_column(Numeric(10, 3))
    quoted_span: Mapped[str | None] = mapped_column(Text)

    extractor: Mapped[str | None] = mapped_column(String(64))  # regex | llm_rag | table | ocr
    model_version: Mapped[str | None] = mapped_column(String(120))

    document: Mapped[BidDocument] = relationship(back_populates="fields")
