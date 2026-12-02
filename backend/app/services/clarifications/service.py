"""
Bidder clarification requests -- the "Buyer Clarifications" flow the brief
describes: "If a document is unclear during technical evaluation, the buyer
may raise a representation/clarification request... before opening the
financial packet."

The draft (subject + body) is composed as a template that fully and
accurately states the finding -- the rule's own label and reason, which are
already officer-facing text -- then optionally polished by an LLM call
through the same record/replay/template policy as the recommendation engine
(services/llm/client.py). Either way it is only ever a *draft*: nothing is
actually sent anywhere. "Sending" a clarification in this prototype means
recording that the officer has issued it and starting its due-by clock, not
dispatching an email or a GeM portal message -- there is no real messaging
integration here, consistent with this whole platform's simulated-data
posture (see PortalAdapter's docstring). The officer reviews and can edit the
draft before sending it; nothing goes out without a human choosing to send it.
"""

from __future__ import annotations

from datetime import timedelta

from sqlalchemy.orm import Session

from app.core.logging import get_logger
from app.db.base import utcnow
from app.models.audit import ClarificationRequest
from app.models.bid import Bid
from app.models.enums import AuditAction, ClarificationStatus
from app.models.user import User
from app.models.verification import RuleResult
from app.services.audit import record_event
from app.services.llm.client import generate_grounded_text

log = get_logger(__name__)

DEFAULT_DUE_DAYS = 7


def _template_draft(bid: Bid, rule_result: RuleResult) -> tuple[str, str]:
    subject = f"Clarification required: {rule_result.label} (Bid {bid.bid_reference})"
    body = (
        f"Dear {bid.bidder.legal_name},\n\n"
        f"During compliance verification of your bid {bid.bid_reference} against tender "
        f"{bid.tender.reference_no} ({bid.tender.title}), the following item requires "
        f"clarification before evaluation can proceed:\n\n"
        f"Requirement: {rule_result.label}\n"
        f"Finding: {rule_result.reason}\n\n"
        f"Please submit the supporting document(s) or a written explanation resolving this "
        f"within {DEFAULT_DUE_DAYS} days of this notice.\n\n"
        f"Regards,\nProcurement Officer\n{bid.tender.organisation}"
    )
    return subject, body


def _llm_prompt(bid: Bid, rule_result: RuleResult, template_body: str) -> str:
    return (
        "Rewrite the following clarification notice from a Government e-Marketplace procurement "
        "officer to a bidder in clear, professional, courteous language. Keep every fact exactly "
        "as given -- do not add, remove, or soften the finding, do not invent details not present "
        "below, and keep it under 150 words.\n\n"
        f"Bidder: {bid.bidder.legal_name}\n"
        f"Bid reference: {bid.bid_reference}\n"
        f"Tender: {bid.tender.reference_no} -- {bid.tender.title}\n"
        f"Requirement: {rule_result.label}\n"
        f"Finding: {rule_result.reason}\n\n"
        f"Draft to rewrite:\n{template_body}"
    )


def draft_clarification(db: Session, bid: Bid, rule_result: RuleResult, actor: User) -> ClarificationRequest:
    subject, template_body = _template_draft(bid, rule_result)

    fixture_key = f"{bid.bid_reference.replace('/', '_')}__{rule_result.rule_key}__{rule_result.effective_outcome}"
    text, generation_mode = generate_grounded_text(
        fixture_namespace="clarifications", fixture_key=fixture_key,
        prompt=_llm_prompt(bid, rule_result, template_body), max_tokens=300,
    )
    body = text or template_body

    row = ClarificationRequest(
        bid_id=bid.id, rule_result_id=rule_result.id, subject=subject, body=body,
        status=ClarificationStatus.DRAFT.value, drafted_by_id=actor.id,
    )
    db.add(row)
    db.commit()
    db.refresh(row)

    record_event(
        db, action=AuditAction.CLARIFICATION_DRAFTED, actor=actor, entity_type="clarification_request",
        entity_id=row.id, bid_id=bid.id,
        summary=f"Drafted a clarification request ({generation_mode}) for '{rule_result.label}' on bid {bid.bid_reference}.",
        new_value={"subject": subject, "generation_mode": generation_mode},
    )
    log.info("clarification_drafted", extra={"bid_id": bid.id, "rule_result_id": rule_result.id, "mode": generation_mode})
    return row


def update_draft(db: Session, clarification: ClarificationRequest, subject: str | None, body: str | None) -> ClarificationRequest:
    if clarification.status != ClarificationStatus.DRAFT.value:
        raise ValueError("Only a draft clarification can be edited -- it has already been sent.")
    if subject is not None:
        clarification.subject = subject
    if body is not None:
        clarification.body = body
    db.commit()
    db.refresh(clarification)
    return clarification


def send_clarification(db: Session, bid: Bid, clarification: ClarificationRequest, actor: User) -> ClarificationRequest:
    if clarification.status != ClarificationStatus.DRAFT.value:
        raise ValueError(f"This clarification is already '{clarification.status}' -- only a draft can be sent.")
    clarification.status = ClarificationStatus.SENT.value
    clarification.sent_at = utcnow()
    clarification.due_by = utcnow() + timedelta(days=DEFAULT_DUE_DAYS)
    db.commit()
    db.refresh(clarification)

    record_event(
        db, action=AuditAction.CLARIFICATION_SENT, actor=actor, entity_type="clarification_request",
        entity_id=clarification.id, bid_id=bid.id,
        summary=f"Sent clarification request '{clarification.subject}' on bid {bid.bid_reference}.",
    )
    return clarification


def record_response(db: Session, bid: Bid, clarification: ClarificationRequest, response_text: str, actor: User) -> ClarificationRequest:
    if clarification.status != ClarificationStatus.SENT.value:
        raise ValueError("Only a sent clarification awaiting a reply can have a response recorded.")
    clarification.response_text = response_text
    clarification.responded_at = utcnow()
    clarification.status = ClarificationStatus.RESPONDED.value
    db.commit()
    db.refresh(clarification)

    record_event(
        db, action=AuditAction.CLARIFICATION_RESPONDED, actor=actor, entity_type="clarification_request",
        entity_id=clarification.id, bid_id=bid.id,
        summary=f"Recorded the bidder's response to '{clarification.subject}' on bid {bid.bid_reference}.",
    )
    return clarification


def close_clarification(db: Session, bid: Bid, clarification: ClarificationRequest, actor: User) -> ClarificationRequest:
    if clarification.status == ClarificationStatus.CLOSED.value:
        return clarification
    clarification.status = ClarificationStatus.CLOSED.value
    db.commit()
    db.refresh(clarification)

    record_event(
        db, action=AuditAction.CLARIFICATION_CLOSED, actor=actor, entity_type="clarification_request",
        entity_id=clarification.id, bid_id=bid.id,
        summary=f"Closed clarification request '{clarification.subject}' on bid {bid.bid_reference}.",
    )
    return clarification
