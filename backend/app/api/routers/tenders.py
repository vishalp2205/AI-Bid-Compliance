"""
Tender authoring: upload a NIT, get back an AI-proposed (LLM or heuristic)
draft requirement set, review/edit it, then lock the tender.

This is the "LLM + NLP automatically extracts tender requirements" feature
from the brief. It was the one piece of the pitch that had no code behind
it prior to this -- tenders were seed data only. The extraction never writes
straight to a locked tender: everything it proposes lands as ordinary,
editable TenderRequirement rows (edited_by_officer starts False, flips True
the moment an officer changes one), and nothing is checkable by the rules
engine until an officer locks the tender, same as if they had typed the
whole requirement set in by hand.
"""

from __future__ import annotations

import json
import tempfile
from pathlib import Path

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.deps import client_context, get_current_user, require_officer
from app.core.logging import get_logger
from app.db.base import utcnow
from app.db.session import get_db
from app.models.enums import AuditAction
from app.models.tender import Tender, TenderRequirement
from app.models.user import User
from app.schemas.tender import (
    TenderExtractMeta,
    TenderExtractResponse,
    TenderListItem,
    TenderOut,
    TenderRequirementCreate,
    TenderRequirementOut,
    TenderRequirementUpdate,
)
from app.services.audit import record_event
from app.services.extraction import pdf_reader
from app.services.rules.evaluators import EVALUATORS
from app.services.tender_extraction.catalog import RULE_CATALOG
from app.services.tender_extraction.service import extract_requirements

router = APIRouter(prefix="/tenders", tags=["tenders"])
log = get_logger(__name__)

_MAX_NIT_MB = 25


def _get_tender_or_404(db: Session, tender_id: str) -> Tender:
    tender = db.get(Tender, tender_id)
    if tender is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, f"No tender with id {tender_id}.")
    return tender


def _requirement_out(row: TenderRequirement) -> TenderRequirementOut:
    # Built explicitly, not via model_validate(from_attributes=True): the ORM
    # column is `parameters_json` (a Text column storing serialised JSON),
    # not `parameters` -- from_attributes would silently getattr-miss on
    # `parameters` and fall back to the schema's `{}` default rather than
    # raising, so every requirement would look like it has no parameters at
    # all. Same class of mismatch compliance.py's `_rule_result_out()` and
    # `_recommendation_out()` already work around for evidence_json/etc.
    try:
        parameters = json.loads(row.parameters_json) if row.parameters_json else {}
    except (ValueError, TypeError):
        parameters = {}
    return TenderRequirementOut(
        id=row.id, rule_key=row.rule_key, category=row.category, label=row.label,
        description=row.description, is_mandatory=row.is_mandatory, weight=float(row.weight),
        parameters=parameters, source_page=row.source_page, source_quote=row.source_quote,
        extraction_confidence=float(row.extraction_confidence) if row.extraction_confidence is not None else None,
        edited_by_officer=row.edited_by_officer, sort_order=row.sort_order,
    )


def _tender_out(tender: Tender) -> TenderOut:
    # Same reason as _requirement_out(): letting Pydantic auto-convert the
    # nested `requirements` relationship via from_attributes would run each
    # row through TenderRequirementOut's own from_attributes path again --
    # the exact parameters/parameters_json mismatch _requirement_out() exists
    # to avoid -- so the nested list is built explicitly through it instead.
    return TenderOut(
        id=tender.id, reference_no=tender.reference_no, title=tender.title,
        organisation=tender.organisation, category=tender.category, description=tender.description,
        estimated_value_inr=float(tender.estimated_value_inr) if tender.estimated_value_inr is not None else None,
        emd_amount_inr=float(tender.emd_amount_inr) if tender.emd_amount_inr is not None else None,
        local_content_threshold_pct=float(tender.local_content_threshold_pct) if tender.local_content_threshold_pct is not None else None,
        msme_reserved=tender.msme_reserved, published_on=tender.published_on, bid_due_on=tender.bid_due_on,
        is_locked=tender.is_locked, locked_at=tender.locked_at, created_at=tender.created_at,
        requirements=[_requirement_out(r) for r in tender.requirements],
    )


@router.get("", response_model=list[TenderListItem])
def list_tenders(db: Session = Depends(get_db), _: User = Depends(get_current_user)) -> list[TenderListItem]:
    counts = dict(
        db.execute(select(TenderRequirement.tender_id, func.count(TenderRequirement.id)).group_by(TenderRequirement.tender_id)).all()
    )
    tenders = db.scalars(select(Tender).order_by(Tender.created_at.desc())).all()
    return [
        TenderListItem(
            id=t.id, reference_no=t.reference_no, title=t.title, category=t.category,
            is_locked=t.is_locked, requirement_count=counts.get(t.id, 0), created_at=t.created_at,
        )
        for t in tenders
    ]


@router.get("/rule-catalogue", summary="The fixed set of checks the extraction step (and manual authoring) can propose")
def get_rule_catalogue(_: User = Depends(get_current_user)) -> list[dict]:
    return [
        {
            "rule_key": key, "category": spec.category, "default_label": spec.default_label,
            "what_it_checks": spec.what_it_checks, "parameter_keys": list(spec.parameter_keys),
            "default_weight": spec.default_weight, "always_include": spec.always_include,
        }
        for key, spec in RULE_CATALOG.items()
    ]


@router.get("/{tender_id}", response_model=TenderOut)
def get_tender(tender_id: str, db: Session = Depends(get_db), _: User = Depends(get_current_user)) -> TenderOut:
    return _tender_out(_get_tender_or_404(db, tender_id))


@router.post(
    "/extract", response_model=TenderExtractResponse, status_code=status.HTTP_201_CREATED,
    summary="Upload a NIT PDF; get back a new draft tender with an AI-proposed requirement set",
)
def extract_tender(
    file: UploadFile = File(...),
    reference_no: str = Form(...),
    title: str = Form(...),
    category: str | None = Form(None),
    estimated_value_inr: float | None = Form(None),
    emd_amount_inr: float | None = Form(None),
    local_content_threshold_pct: float | None = Form(None),
    msme_reserved: bool = Form(False),
    published_on: str | None = Form(None),
    bid_due_on: str | None = Form(None),
    db: Session = Depends(get_db),
    user: User = Depends(require_officer),
    ctx: dict = Depends(client_context),
) -> TenderExtractResponse:
    meta = TenderExtractMeta(
        reference_no=reference_no, title=title, category=category,
        estimated_value_inr=estimated_value_inr, emd_amount_inr=emd_amount_inr,
        local_content_threshold_pct=local_content_threshold_pct, msme_reserved=msme_reserved,
        published_on=published_on or None, bid_due_on=bid_due_on or None,
    )

    if db.scalar(select(Tender).where(Tender.reference_no == meta.reference_no)) is not None:
        raise HTTPException(status.HTTP_409_CONFLICT, f"A tender with reference {meta.reference_no} already exists.")

    if not file.filename or not file.filename.lower().endswith(".pdf"):
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, "The NIT must be uploaded as a .pdf file.")

    raw = file.file.read()
    if len(raw) > _MAX_NIT_MB * 1024 * 1024:
        raise HTTPException(status.HTTP_413_REQUEST_ENTITY_TOO_LARGE, f"The NIT exceeds the {_MAX_NIT_MB}MB limit.")
    if not raw.startswith(b"%PDF-"):
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, "That file is not a valid PDF.")

    # Extracted to a throwaway temp file (not stored under STORAGE_DIR) --
    # the NIT itself isn't a document this feature persists or re-serves,
    # only the requirements it proposes are.
    with tempfile.NamedTemporaryFile(suffix=".pdf", delete=False) as tmp:
        tmp.write(raw)
        tmp_path = tmp.name
    try:
        doc_text = pdf_reader.extract_text(tmp_path)
    finally:
        Path(tmp_path).unlink(missing_ok=True)

    if not doc_text.full_text.strip():
        raise HTTPException(
            status.HTTP_422_UNPROCESSABLE_ENTITY,
            "No text could be read from this PDF (and OCR is unavailable on this server), "
            "so requirements cannot be proposed automatically. Add the tender manually instead.",
        )

    result = extract_requirements(doc_text.full_text)

    tender = Tender(
        reference_no=meta.reference_no, title=meta.title, category=meta.category,
        estimated_value_inr=meta.estimated_value_inr, emd_amount_inr=meta.emd_amount_inr,
        local_content_threshold_pct=meta.local_content_threshold_pct, msme_reserved=meta.msme_reserved,
        published_on=meta.published_on, bid_due_on=meta.bid_due_on,
    )
    db.add(tender)
    db.flush()  # assigns tender.id without committing

    for sort_order, proposal in enumerate(result.requirements):
        db.add(TenderRequirement(
            tender_id=tender.id, rule_key=proposal.rule_key, category=proposal.category,
            label=proposal.label, is_mandatory=proposal.is_mandatory, weight=proposal.weight,
            parameters_json=json.dumps(proposal.parameters) if proposal.parameters else None,
            source_page=proposal.source_page, source_quote=proposal.source_quote,
            extraction_confidence=proposal.extraction_confidence, edited_by_officer=False,
            sort_order=sort_order,
        ))

    record_event(
        db, action=AuditAction.TENDER_CREATED, actor=user, entity_type="tender", entity_id=tender.id,
        summary=(
            f"Created draft tender {tender.reference_no} from an uploaded NIT; "
            f"{len(result.requirements)} requirement(s) proposed ({result.generation_mode})."
        ),
        new_value={"generation_mode": result.generation_mode, "requirement_count": len(result.requirements)},
        ip_address=ctx["ip_address"], user_agent=ctx["user_agent"], commit=False,
    )
    db.commit()
    db.refresh(tender)

    return TenderExtractResponse(tender=_tender_out(tender), generation_mode=result.generation_mode)


@router.post(
    "/{tender_id}/requirements", response_model=TenderRequirementOut, status_code=status.HTTP_201_CREATED,
    summary="Add one requirement by hand (e.g. a rule the AI proposal missed)",
)
def add_requirement(
    tender_id: str, payload: TenderRequirementCreate,
    db: Session = Depends(get_db), user: User = Depends(require_officer), ctx: dict = Depends(client_context),
) -> TenderRequirementOut:
    tender = _get_tender_or_404(db, tender_id)
    if tender.is_locked:
        raise HTTPException(status.HTTP_409_CONFLICT, "This tender is locked; its requirement set can no longer be edited.")
    if payload.rule_key not in EVALUATORS:
        raise HTTPException(
            status.HTTP_422_UNPROCESSABLE_ENTITY,
            f"'{payload.rule_key}' has no evaluator in the rules engine. Valid rule_keys: {sorted(EVALUATORS)}",
        )
    max_sort = db.scalar(select(func.max(TenderRequirement.sort_order)).where(TenderRequirement.tender_id == tender.id)) or 0
    row = TenderRequirement(
        tender_id=tender.id, rule_key=payload.rule_key, category=payload.category, label=payload.label,
        description=payload.description, is_mandatory=payload.is_mandatory, weight=payload.weight,
        parameters_json=json.dumps(payload.parameters) if payload.parameters else None,
        edited_by_officer=True, sort_order=max_sort + 1,
    )
    db.add(row)
    record_event(
        db, action=AuditAction.TENDER_REQUIREMENT_EDITED, actor=user, entity_type="tender", entity_id=tender.id,
        summary=f"Added requirement '{payload.label}' ({payload.rule_key}) to tender {tender.reference_no}.",
        ip_address=ctx["ip_address"], user_agent=ctx["user_agent"], commit=False,
    )
    db.commit()
    db.refresh(row)
    return _requirement_out(row)


@router.patch(
    "/{tender_id}/requirements/{requirement_id}", response_model=TenderRequirementOut,
    summary="Edit one AI-proposed (or manually added) requirement before locking",
)
def update_requirement(
    tender_id: str, requirement_id: str, payload: TenderRequirementUpdate,
    db: Session = Depends(get_db), user: User = Depends(require_officer), ctx: dict = Depends(client_context),
) -> TenderRequirementOut:
    tender = _get_tender_or_404(db, tender_id)
    if tender.is_locked:
        raise HTTPException(status.HTTP_409_CONFLICT, "This tender is locked; its requirement set can no longer be edited.")
    row = db.get(TenderRequirement, requirement_id)
    if row is None or row.tender_id != tender_id:
        raise HTTPException(status.HTTP_404_NOT_FOUND, f"No requirement {requirement_id} on tender {tender_id}.")

    before = {"label": row.label, "is_mandatory": row.is_mandatory, "weight": float(row.weight)}
    if payload.label is not None:
        row.label = payload.label
    if payload.description is not None:
        row.description = payload.description
    if payload.category is not None:
        row.category = payload.category
    if payload.is_mandatory is not None:
        row.is_mandatory = payload.is_mandatory
    if payload.weight is not None:
        row.weight = payload.weight
    if payload.parameters is not None:
        row.parameters_json = json.dumps(payload.parameters) if payload.parameters else None
    row.edited_by_officer = True

    record_event(
        db, action=AuditAction.TENDER_REQUIREMENT_EDITED, actor=user, entity_type="tender_requirement",
        entity_id=row.id, bid_id=None, summary=f"Edited requirement '{row.label}' on tender {tender.reference_no}.",
        previous_value=before, new_value={"label": row.label, "is_mandatory": row.is_mandatory, "weight": float(row.weight)},
        ip_address=ctx["ip_address"], user_agent=ctx["user_agent"], commit=False,
    )
    db.commit()
    db.refresh(row)
    return _requirement_out(row)


@router.delete("/{tender_id}/requirements/{requirement_id}", status_code=status.HTTP_204_NO_CONTENT, response_model=None)
def delete_requirement(
    tender_id: str, requirement_id: str,
    db: Session = Depends(get_db), user: User = Depends(require_officer), ctx: dict = Depends(client_context),
) -> None:
    tender = _get_tender_or_404(db, tender_id)
    if tender.is_locked:
        raise HTTPException(status.HTTP_409_CONFLICT, "This tender is locked; its requirement set can no longer be edited.")
    row = db.get(TenderRequirement, requirement_id)
    if row is None or row.tender_id != tender_id:
        raise HTTPException(status.HTTP_404_NOT_FOUND, f"No requirement {requirement_id} on tender {tender_id}.")
    label = row.label
    db.delete(row)
    record_event(
        db, action=AuditAction.TENDER_REQUIREMENT_EDITED, actor=user, entity_type="tender", entity_id=tender.id,
        summary=f"Removed requirement '{label}' from tender {tender.reference_no} before locking.",
        ip_address=ctx["ip_address"], user_agent=ctx["user_agent"], commit=False,
    )
    db.commit()


@router.post("/{tender_id}/lock", response_model=TenderOut, summary="Freeze the requirement set; every bid on this tender is judged against it")
def lock_tender(
    tender_id: str, db: Session = Depends(get_db), user: User = Depends(require_officer), ctx: dict = Depends(client_context),
) -> TenderOut:
    tender = _get_tender_or_404(db, tender_id)
    if tender.is_locked:
        raise HTTPException(status.HTTP_409_CONFLICT, "This tender is already locked.")
    if not tender.requirements:
        raise HTTPException(status.HTTP_409_CONFLICT, "Cannot lock a tender with no requirements.")
    tender.is_locked = True
    tender.locked_at = utcnow()
    tender.locked_by_id = user.id
    record_event(
        db, action=AuditAction.TENDER_LOCKED, actor=user, entity_type="tender", entity_id=tender.id,
        summary=f"Locked tender {tender.reference_no} with {len(tender.requirements)} requirement(s).",
        ip_address=ctx["ip_address"], user_agent=ctx["user_agent"], commit=False,
    )
    db.commit()
    db.refresh(tender)
    return _tender_out(tender)
