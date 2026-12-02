"""
Document upload, listing, reclassification and the page-image endpoint the
viewer uses to render a highlight overlay without a PDF.js dependency.

Every write here goes through the same audit trail as everything else in the
system: an upload, a reclassify and a re-extraction are each their own event.
"""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Response, UploadFile, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.deps import client_context, get_current_user, require_officer
from app.core.logging import get_logger
from app.db.session import get_db
from app.models.bid import Bid
from app.models.document import BidDocument, ExtractedField
from app.models.enums import AuditAction, DocumentType
from app.models.user import User
from app.schemas.document import (
    BidDocumentOut,
    DocumentTypeOption,
    ExtractedFieldOut,
    ReclassifyRequest,
)
from app.services.audit import record_event
from app.services.extraction import pdf_reader
from app.services.extraction.pipeline import run_extraction
from app.services.storage import UploadRejected, delete_stored_file, save_upload

router = APIRouter(tags=["documents"])
log = get_logger(__name__)


def _get_bid_or_404(db: Session, bid_id: str) -> Bid:
    bid = db.get(Bid, bid_id)
    if bid is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, f"No bid with id {bid_id}.")
    return bid


def _get_document_or_404(db: Session, document_id: str) -> BidDocument:
    document = db.get(BidDocument, document_id)
    if document is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, f"No document with id {document_id}.")
    return document


def _field_out(field: ExtractedField) -> ExtractedFieldOut:
    bbox = None
    if field.bbox_x0 is not None:
        bbox = [float(field.bbox_x0), float(field.bbox_y0), float(field.bbox_x1), float(field.bbox_y1)]
    return ExtractedFieldOut(
        id=field.id, field_key=field.field_key, raw_value=field.raw_value,
        normalised_value=field.normalised_value, value_type=field.value_type,
        confidence=float(field.confidence) if field.confidence is not None else None,
        needs_review=field.needs_review, page=field.page, bbox=bbox,
        quoted_span=field.quoted_span, extractor=field.extractor,
    )


def _document_out(document: BidDocument) -> BidDocumentOut:
    out = BidDocumentOut.model_validate(document)
    out.fields = [_field_out(f) for f in document.fields]
    return out


@router.get("/documents/types", response_model=list[DocumentTypeOption])
def list_document_types(_: User = Depends(get_current_user)) -> list[DocumentTypeOption]:
    """Powers the reclassify dropdown in the frontend."""
    return [
        DocumentTypeOption(value=t.value, label=t.value.replace("_", " ").title())
        for t in DocumentType
    ]


@router.post(
    "/bids/{bid_id}/documents",
    response_model=BidDocumentOut,
    status_code=status.HTTP_201_CREATED,
    summary="Upload one bidder document and run extraction on it immediately",
)
def upload_document(
    bid_id: str,
    file: UploadFile,
    request_ctx: dict = Depends(client_context),
    db: Session = Depends(get_db),
    user: User = Depends(require_officer),
) -> BidDocumentOut:
    bid = _get_bid_or_404(db, bid_id)
    raw = file.file.read()

    try:
        stored = save_upload(bid_id, file, raw)
    except UploadRejected as exc:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, str(exc)) from exc

    document = BidDocument(
        bid_id=bid.id,
        original_filename=stored.original_filename,
        stored_filename=stored.relative_path,
        content_type=stored.content_type,
        size_bytes=stored.size_bytes,
        sha256=stored.sha256,
    )
    db.add(document)
    db.commit()
    db.refresh(document)

    record_event(
        db, action=AuditAction.DOCUMENT_UPLOADED, actor=user, entity_type="bid_document",
        entity_id=document.id, bid_id=bid.id,
        summary=f"Uploaded '{stored.original_filename}' ({stored.size_bytes} bytes) to bid {bid.bid_reference}",
        new_value={"sha256": stored.sha256, "size_bytes": stored.size_bytes},
        ip_address=request_ctx["ip_address"], user_agent=request_ctx["user_agent"],
    )

    document.stored_path = stored.absolute_path  # transient attribute, see pipeline.py
    document = run_extraction(db, document)

    log.info("document_uploaded", extra={"bid_id": bid.id, "document_id": document.id,
                                          "doc_type": document.doc_type})
    return _document_out(document)


@router.get("/bids/{bid_id}/documents", response_model=list[BidDocumentOut])
def list_documents(bid_id: str, db: Session = Depends(get_db), _: User = Depends(get_current_user)) -> list[BidDocumentOut]:
    _get_bid_or_404(db, bid_id)
    documents = db.scalars(
        select(BidDocument).where(BidDocument.bid_id == bid_id).order_by(BidDocument.created_at)
    ).all()
    return [_document_out(d) for d in documents]


@router.get("/documents/{document_id}", response_model=BidDocumentOut)
def get_document(document_id: str, db: Session = Depends(get_db), _: User = Depends(get_current_user)) -> BidDocumentOut:
    return _document_out(_get_document_or_404(db, document_id))


@router.patch("/documents/{document_id}/reclassify", response_model=BidDocumentOut,
              summary="Officer override of the document type, with re-extraction")
def reclassify_document(
    document_id: str, payload: ReclassifyRequest,
    request_ctx: dict = Depends(client_context),
    db: Session = Depends(get_db), user: User = Depends(require_officer),
) -> BidDocumentOut:
    document = _get_document_or_404(db, document_id)
    try:
        new_type = DocumentType(payload.doc_type)
    except ValueError as exc:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY,
                             f"'{payload.doc_type}' is not a recognised document type.") from exc

    previous_type = document.doc_type
    document.doc_type = new_type.value
    document.doc_type_set_by_officer = True
    document.doc_type_confidence = 1.0
    db.add(document)
    db.commit()

    record_event(
        db, action=AuditAction.DOCUMENT_RECLASSIFIED, actor=user, entity_type="bid_document",
        entity_id=document.id, bid_id=document.bid_id,
        summary=f"Reclassified '{document.original_filename}' from {previous_type} to {new_type.value}",
        previous_value=previous_type, new_value=new_type.value,
        ip_address=request_ctx["ip_address"], user_agent=request_ctx["user_agent"],
    )

    document.stored_path = settings.storage_path / document.stored_filename
    document = run_extraction(db, document)
    return _document_out(document)


@router.get("/documents/{document_id}/pages/{page_number}/image",
            summary="Render one page as a PNG, for the document viewer")
def get_page_image(document_id: str, page_number: int, db: Session = Depends(get_db),
                    _: User = Depends(get_current_user)) -> Response:
    document = _get_document_or_404(db, document_id)
    absolute_path = settings.storage_path / document.stored_filename
    try:
        png_bytes = pdf_reader.render_page_png(str(absolute_path), page_number)
    except (FileNotFoundError, ValueError) as exc:
        raise HTTPException(status.HTTP_404_NOT_FOUND, str(exc)) from exc
    return Response(content=png_bytes, media_type="image/png")


@router.delete("/documents/{document_id}", status_code=status.HTTP_204_NO_CONTENT, response_model=None)
def delete_document(document_id: str, request_ctx: dict = Depends(client_context),
                     db: Session = Depends(get_db), user: User = Depends(require_officer)) -> None:
    document = _get_document_or_404(db, document_id)
    delete_stored_file(document.stored_filename)
    record_event(
        db, action=AuditAction.DOCUMENT_RECLASSIFIED, actor=user, entity_type="bid_document",
        entity_id=document.id, bid_id=document.bid_id,
        summary=f"Deleted '{document.original_filename}'",
        ip_address=request_ctx["ip_address"], user_agent=request_ctx["user_agent"],
    )
    db.delete(document)
    db.commit()
