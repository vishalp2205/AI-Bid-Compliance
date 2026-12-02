"""
One evaluator function per rule_key.

Every evaluator is a pure function of an `EvalContext` -- it never touches the
database directly, which is what makes the whole rules engine unit-testable
without a running app. The context carries exactly what a real check would
have available: this bid's portal verification results, the fields extracted
from this bid's documents, which document types were uploaded, and the
bidder's own registration record.

The two data sources map onto the two kinds of requirement the brief
describes:
  - statutory / integrity checks (GST, PAN, Udyam, EPFO, ESIC, debarment) are
    answered by the Portal Adapter Layer -- see PORTAL_MAP below.
  - tender-specific and technical checks (turnover, past experience,
    solvency, local content, EMD, BIS test reports) have no government
    portal behind them; they are self-declared by the bidder and evidenced by
    an uploaded document, so they are answered from ExtractedField /
    BidDocument rows produced by the Phase 2 extraction pipeline.

A rule that cannot be evaluated -- the relevant portal hasn't been run yet,
or no document carrying the needed field has been uploaded -- returns
NEEDS_HUMAN_REVIEW rather than guessing PASS or FAIL. That is a deliberate,
brief-mandated failure mode: "identify missing or inconsistent information"
means an absence of evidence is itself a finding, not silence.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from app.models.bidder import Bidder
from app.models.document import BidDocument, ExtractedField
from app.models.enums import PortalSource, PortalStatus, RuleOutcome
from app.models.verification import PortalVerification


@dataclass
class EvalContext:
    bidder: Bidder
    parameters: dict
    portal_by_source: dict[str, PortalVerification] = field(default_factory=dict)
    # field_key -> extracted rows across every document on this bid, highest
    # confidence first, so evaluators reading [0] get the most trustworthy one.
    fields_by_key: dict[str, list[ExtractedField]] = field(default_factory=dict)
    documents_by_type: dict[str, list[BidDocument]] = field(default_factory=dict)

    def portal(self, source: PortalSource) -> PortalVerification | None:
        return self.portal_by_source.get(source.value)

    def field(self, key: str) -> ExtractedField | None:
        rows = self.fields_by_key.get(key)
        return rows[0] if rows else None

    def fields(self, key: str) -> list[ExtractedField]:
        return self.fields_by_key.get(key, [])

    def documents(self, doc_type) -> list[BidDocument]:
        value = doc_type.value if hasattr(doc_type, "value") else doc_type
        return self.documents_by_type.get(value, [])

    def amount(self, key: str) -> float | None:
        """Parse an amount-typed extracted field's normalised value."""
        row = self.field(key)
        if row is None or row.normalised_value is None:
            return None
        try:
            return float(row.normalised_value)
        except (TypeError, ValueError):
            return None


@dataclass
class EvalOutcome:
    outcome: RuleOutcome
    reason: str
    evidence: list[dict] = field(default_factory=list)


def _portal_evidence(pv: PortalVerification) -> dict:
    return {
        "type": "portal",
        "source": pv.source,
        "status": pv.status,
        "lookup_key": pv.lookup_key,
        "message": pv.message,
        "fetched_at": pv.fetched_at.isoformat() if pv.fetched_at else None,
    }


def _field_evidence(row: ExtractedField) -> dict:
    return {
        "type": "document_field",
        "document_id": row.document_id,
        "field_key": row.field_key,
        "value": row.normalised_value or row.raw_value,
        "page": row.page,
        "quoted_span": row.quoted_span,
        "confidence": float(row.confidence) if row.confidence is not None else None,
    }


def _no_verification(source: PortalSource) -> EvalOutcome:
    return EvalOutcome(
        RuleOutcome.NEEDS_HUMAN_REVIEW,
        f"Portal verification for {source.value.upper()} has not been run for this bid yet. "
        "Run portal verification, then re-evaluate compliance.",
    )


# ---------------------------------------------------------------------------
# Statutory checks -- answered by the Portal Adapter Layer
# ---------------------------------------------------------------------------


def gst_registration_active(ctx: EvalContext) -> EvalOutcome:
    pv = ctx.portal(PortalSource.GSTN)
    if pv is None:
        return _no_verification(PortalSource.GSTN)
    ev = [_portal_evidence(pv)]
    if pv.status == PortalStatus.VERIFIED.value:
        return EvalOutcome(RuleOutcome.PASS, "GST registration is active on the GSTN portal.", ev)
    if pv.status == PortalStatus.EXPIRED.value:
        return EvalOutcome(RuleOutcome.FAIL, pv.message or "GST registration is not active.", ev)
    if pv.status in (PortalStatus.NOT_APPLICABLE.value, PortalStatus.MISSING.value):
        return EvalOutcome(RuleOutcome.FAIL, "No GSTIN was submitted; GST registration is mandatory.", ev)
    return EvalOutcome(RuleOutcome.FAIL, pv.message or "GST registration could not be verified.", ev)


def gst_returns_filed(ctx: EvalContext) -> EvalOutcome:
    pv = ctx.portal(PortalSource.GSTN)
    if pv is None:
        return _no_verification(PortalSource.GSTN)
    ev = [_portal_evidence(pv)]
    if pv.status != PortalStatus.VERIFIED.value:
        return EvalOutcome(
            RuleOutcome.FAIL,
            "GST returns could not be checked because the registration itself is not active.",
            ev,
        )

    import json

    required = int(ctx.parameters.get("periods", 6))
    filed = None
    if pv.raw_response_json:
        try:
            filed = json.loads(pv.raw_response_json).get("returns_filed_last_6_periods")
        except (ValueError, TypeError):
            filed = None
    if filed is None:
        return EvalOutcome(
            RuleOutcome.NEEDS_HUMAN_REVIEW,
            "GSTR-3B filing history was not returned by the portal check; verify manually.",
            ev,
        )
    if filed >= required:
        return EvalOutcome(RuleOutcome.PASS, f"GSTR-3B filed for {filed} of the last 6 tax periods.", ev)
    if filed >= required - 2:
        return EvalOutcome(
            RuleOutcome.WARN,
            f"GSTR-3B filed for only {filed} of the last 6 tax periods (needs {required}). "
            f"{pv.message or ''}".strip(),
            ev,
        )
    return EvalOutcome(
        RuleOutcome.FAIL,
        f"GSTR-3B filed for only {filed} of the last 6 tax periods (needs {required}). "
        f"{pv.message or ''}".strip(),
        ev,
    )


def pan_valid_and_linked(ctx: EvalContext) -> EvalOutcome:
    pv = ctx.portal(PortalSource.PAN)
    if pv is None:
        return _no_verification(PortalSource.PAN)
    ev = [_portal_evidence(pv)]
    if pv.status == PortalStatus.VERIFIED.value:
        return EvalOutcome(RuleOutcome.PASS, "PAN is valid and consistent with the submitted GSTIN.", ev)
    if pv.status == PortalStatus.MISMATCH.value:
        return EvalOutcome(RuleOutcome.FAIL, pv.message or "PAN does not match the GSTIN.", ev)
    return EvalOutcome(RuleOutcome.FAIL, pv.message or "PAN could not be verified.", ev)


def itr_filed_recent(ctx: EvalContext) -> EvalOutcome:
    from app.models.enums import DocumentType

    docs = ctx.documents(DocumentType.INCOME_TAX_RETURN)
    required_years = int(ctx.parameters.get("years", 3))
    if not docs:
        return EvalOutcome(
            RuleOutcome.NEEDS_HUMAN_REVIEW,
            "No document classified as an Income Tax Return was found among the bid's uploads.",
        )
    ev = [{"type": "document", "document_id": d.id, "doc_type": d.doc_type} for d in docs]
    if len(docs) >= required_years:
        return EvalOutcome(
            RuleOutcome.PASS,
            f"{len(docs)} income tax return document(s) on file, covering the required {required_years} years.",
            ev,
        )
    return EvalOutcome(
        RuleOutcome.WARN,
        f"Only {len(docs)} income tax return document(s) on file; {required_years} years are required. "
        "Confirm whether the remaining years were submitted as a combined filing.",
        ev,
    )


def mca_company_active(ctx: EvalContext) -> EvalOutcome:
    pv = ctx.portal(PortalSource.MCA21)
    if pv is None:
        return _no_verification(PortalSource.MCA21)
    ev = [_portal_evidence(pv)]
    if pv.status == PortalStatus.VERIFIED.value:
        return EvalOutcome(RuleOutcome.PASS, "Company status is Active on MCA21.", ev)
    if pv.status == PortalStatus.NOT_APPLICABLE.value:
        return EvalOutcome(RuleOutcome.NOT_APPLICABLE, pv.message or "Bidder is not a registered company.", ev)
    return EvalOutcome(RuleOutcome.WARN, pv.message or "MCA21 company status could not be confirmed.", ev)


def udyam_registration_valid(ctx: EvalContext) -> EvalOutcome:
    pv = ctx.portal(PortalSource.UDYAM)
    if pv is None:
        return _no_verification(PortalSource.UDYAM)
    ev = [_portal_evidence(pv)]
    allowed = {c.lower() for c in ctx.parameters.get("allowed_categories", ["micro", "small", "medium"])}
    if pv.status == PortalStatus.NOT_APPLICABLE.value:
        return EvalOutcome(RuleOutcome.FAIL, "No Udyam registration number was submitted.", ev)
    if pv.status == PortalStatus.NOT_VERIFIED.value:
        return EvalOutcome(RuleOutcome.FAIL, pv.message or "Udyam registration could not be verified.", ev)
    # VERIFIED or MISMATCH both indicate a registration exists -- name
    # consistency is judged by udyam_name_matches_pan below, independently.
    category = (ctx.bidder.msme_category or "").lower()
    if category and category not in allowed:
        return EvalOutcome(
            RuleOutcome.FAIL,
            f"Udyam registration is in the '{category}' category; this tender requires "
            f"one of {sorted(allowed)}.",
            ev,
        )
    return EvalOutcome(RuleOutcome.PASS, "Udyam registration is valid for the required enterprise category.", ev)


def udyam_name_matches_pan(ctx: EvalContext) -> EvalOutcome:
    pv = ctx.portal(PortalSource.UDYAM)
    if pv is None:
        return _no_verification(PortalSource.UDYAM)
    ev = [_portal_evidence(pv)]
    if pv.status == PortalStatus.MISMATCH.value:
        return EvalOutcome(RuleOutcome.FAIL, pv.message or "Udyam name does not match the PAN record.", ev)
    if pv.status == PortalStatus.VERIFIED.value:
        return EvalOutcome(RuleOutcome.PASS, "Enterprise name on the Udyam record matches the bidder's PAN record.", ev)
    return EvalOutcome(RuleOutcome.NEEDS_HUMAN_REVIEW, "Udyam record could not be checked against the PAN name.", ev)


def epfo_registration_active(ctx: EvalContext) -> EvalOutcome:
    pv = ctx.portal(PortalSource.EPFO)
    if pv is None:
        return _no_verification(PortalSource.EPFO)
    ev = [_portal_evidence(pv)]
    if pv.status == PortalStatus.VERIFIED.value:
        return EvalOutcome(RuleOutcome.PASS, pv.message or "EPFO establishment is active.", ev)
    return EvalOutcome(RuleOutcome.FAIL, pv.message or "No active EPFO registration was found.", ev)


def esic_registration_active(ctx: EvalContext) -> EvalOutcome:
    pv = ctx.portal(PortalSource.ESIC)
    if pv is None:
        return _no_verification(PortalSource.ESIC)
    ev = [_portal_evidence(pv)]
    if pv.status == PortalStatus.VERIFIED.value:
        return EvalOutcome(RuleOutcome.PASS, pv.message or "ESIC registration is active.", ev)
    return EvalOutcome(RuleOutcome.FAIL, pv.message or "No active ESIC registration was found.", ev)


# ---------------------------------------------------------------------------
# Tender PQ / technical / financial checks -- answered from extracted fields
# ---------------------------------------------------------------------------


def pq_average_turnover(ctx: EvalContext) -> EvalOutcome:
    row = ctx.field("turnover_inr")
    threshold = float(ctx.parameters.get("min_average_turnover_inr", 0))
    if row is None:
        return EvalOutcome(
            RuleOutcome.NEEDS_HUMAN_REVIEW,
            "No turnover figure was extracted from the bidder's financial documents.",
        )
    value = ctx.amount("turnover_inr")
    if value is None:
        return EvalOutcome(RuleOutcome.NEEDS_HUMAN_REVIEW, "The extracted turnover figure could not be parsed as an amount.", [_field_evidence(row)])
    ev = [_field_evidence(row)]
    if value >= threshold:
        return EvalOutcome(RuleOutcome.PASS, f"Average annual turnover of Rs. {value:,.0f} meets the Rs. {threshold:,.0f} threshold.", ev)
    return EvalOutcome(RuleOutcome.FAIL, f"Average annual turnover of Rs. {value:,.0f} is below the required Rs. {threshold:,.0f}.", ev)


def pq_past_experience(ctx: EvalContext) -> EvalOutcome:
    rows = ctx.fields("order_value_inr")
    min_order = float(ctx.parameters.get("min_order_value_inr", 0))
    min_orders = int(ctx.parameters.get("min_orders", 1))
    if not rows:
        return EvalOutcome(
            RuleOutcome.NEEDS_HUMAN_REVIEW,
            "No work order / completion certificate values were extracted from the bid documents.",
        )
    qualifying = []
    for r in rows:
        try:
            if r.normalised_value and float(r.normalised_value) >= min_order:
                qualifying.append(r)
        except (TypeError, ValueError):
            continue
    ev = [_field_evidence(r) for r in qualifying] or [_field_evidence(r) for r in rows[:3]]
    if len(qualifying) >= min_orders:
        return EvalOutcome(
            RuleOutcome.PASS,
            f"{len(qualifying)} order(s) of at least Rs. {min_order:,.0f} found, meeting the requirement of {min_orders}.",
            ev,
        )
    return EvalOutcome(
        RuleOutcome.FAIL,
        f"Only {len(qualifying)} order(s) of at least Rs. {min_order:,.0f} found; {min_orders} required.",
        ev,
    )


def pq_solvency(ctx: EvalContext) -> EvalOutcome:
    row = ctx.field("solvency_amount_inr")
    threshold = float(ctx.parameters.get("min_solvency_inr", 0))
    if row is None:
        return EvalOutcome(
            RuleOutcome.NEEDS_HUMAN_REVIEW,
            "No solvency certificate amount was extracted from the bid documents.",
        )
    value = ctx.amount("solvency_amount_inr")
    ev = [_field_evidence(row)]
    if value is None:
        return EvalOutcome(RuleOutcome.NEEDS_HUMAN_REVIEW, "The extracted solvency amount could not be parsed.", ev)
    if value >= threshold:
        return EvalOutcome(RuleOutcome.PASS, f"Solvency certificate for Rs. {value:,.0f} meets the Rs. {threshold:,.0f} threshold.", ev)
    return EvalOutcome(RuleOutcome.FAIL, f"Solvency certificate for Rs. {value:,.0f} is below the required Rs. {threshold:,.0f}.", ev)


def tech_bis_certification(ctx: EvalContext) -> EvalOutcome:
    pv = ctx.portal(PortalSource.BIS)
    if pv is None:
        return _no_verification(PortalSource.BIS)
    ev = [_portal_evidence(pv)]
    if pv.status == PortalStatus.VERIFIED.value:
        return EvalOutcome(RuleOutcome.PASS, pv.message or "BIS licence is valid for the declared product.", ev)
    return EvalOutcome(RuleOutcome.FAIL, pv.message or "No matching BIS licence was found.", ev)


def tech_test_report_nabl(ctx: EvalContext) -> EvalOutcome:
    from app.models.enums import DocumentType

    docs = ctx.documents(DocumentType.TEST_REPORT)
    if not docs:
        return EvalOutcome(
            RuleOutcome.FAIL,
            "No document classified as a material test report was found among the bid's uploads.",
        )
    ev = [{"type": "document", "document_id": d.id, "doc_type": d.doc_type} for d in docs]
    low_conf = [d for d in docs if (d.doc_type_confidence or 0) < 0.55]
    if low_conf:
        return EvalOutcome(
            RuleOutcome.NEEDS_HUMAN_REVIEW,
            "A test report was uploaded but classification confidence is low; an officer should confirm it is from an NABL-accredited lab.",
            ev,
        )
    return EvalOutcome(RuleOutcome.PASS, "Material test report is on file.", ev)


def mii_local_content(ctx: EvalContext) -> EvalOutcome:
    row = ctx.field("local_content_pct")
    threshold = float(ctx.parameters.get("min_local_content_pct", 50))
    if row is None:
        return EvalOutcome(
            RuleOutcome.NEEDS_HUMAN_REVIEW,
            "No local content percentage was extracted from the bidder's declaration.",
        )
    value = ctx.amount("local_content_pct")
    ev = [_field_evidence(row)]
    if value is None:
        return EvalOutcome(RuleOutcome.NEEDS_HUMAN_REVIEW, "The declared local content percentage could not be parsed.", ev)
    if value >= threshold:
        return EvalOutcome(RuleOutcome.PASS, f"Declared local content of {value:.0f}% meets the {threshold:.0f}% threshold.", ev)
    return EvalOutcome(RuleOutcome.FAIL, f"Declared local content of {value:.0f}% is below the required {threshold:.0f}%.", ev)


def emd_paid_or_exempt(ctx: EvalContext) -> EvalOutcome:
    from app.models.enums import DocumentType

    required = float(ctx.parameters.get("emd_amount_inr", 0))
    emd_row = ctx.field("emd_amount_inr")
    exemption_docs = ctx.documents(DocumentType.EMD_EXEMPTION_PROOF)

    if exemption_docs and ctx.bidder.is_msme:
        ev = [{"type": "document", "document_id": d.id, "doc_type": d.doc_type} for d in exemption_docs]
        return EvalOutcome(RuleOutcome.PASS, "MSME EMD exemption claimed and supported by a submitted proof document.", ev)

    if emd_row is not None:
        value = ctx.amount("emd_amount_inr")
        ev = [_field_evidence(emd_row)]
        if value is not None and value >= required:
            return EvalOutcome(RuleOutcome.PASS, f"EMD instrument for Rs. {value:,.0f} meets the required Rs. {required:,.0f}.", ev)
        if value is not None:
            return EvalOutcome(RuleOutcome.FAIL, f"EMD instrument for Rs. {value:,.0f} is short of the required Rs. {required:,.0f}.", ev)
        return EvalOutcome(RuleOutcome.NEEDS_HUMAN_REVIEW, "An EMD instrument was uploaded but its amount could not be parsed.", ev)

    if exemption_docs:
        ev = [{"type": "document", "document_id": d.id, "doc_type": d.doc_type} for d in exemption_docs]
        return EvalOutcome(
            RuleOutcome.NEEDS_HUMAN_REVIEW,
            "An EMD exemption was claimed but the bidder's MSME/Udyam status was not confirmed; verify manually.",
            ev,
        )

    return EvalOutcome(
        RuleOutcome.FAIL,
        "Neither an EMD instrument nor a valid MSME/Startup exemption proof was found among the bid's uploads.",
    )


def integrity_not_debarred(ctx: EvalContext) -> EvalOutcome:
    pv = ctx.portal(PortalSource.DEBARMENT)
    if pv is None:
        return _no_verification(PortalSource.DEBARMENT)
    ev = [_portal_evidence(pv)]
    if pv.status == PortalStatus.VERIFIED.value:
        return EvalOutcome(RuleOutcome.PASS, "No debarment or blacklisting record was found.", ev)
    if pv.status == PortalStatus.NOT_APPLICABLE.value:
        return EvalOutcome(RuleOutcome.PASS, "Debarment check not applicable; no adverse record found.", ev)
    # Any other status from the DebarmentAdapter reports an adverse record --
    # see the comment in services/portals/adapters.py::DebarmentAdapter.
    return EvalOutcome(RuleOutcome.FAIL, pv.message or "An adverse debarment/blacklisting record was found.", ev)


EVALUATORS = {
    "gst.registration_active": gst_registration_active,
    "gst.returns_filed": gst_returns_filed,
    "pan.valid_and_linked": pan_valid_and_linked,
    "itr.filed_recent": itr_filed_recent,
    "mca.company_active": mca_company_active,
    "udyam.registration_valid": udyam_registration_valid,
    "udyam.name_matches_pan": udyam_name_matches_pan,
    "epfo.registration_active": epfo_registration_active,
    "esic.registration_active": esic_registration_active,
    "pq.average_turnover": pq_average_turnover,
    "pq.past_experience": pq_past_experience,
    "pq.solvency": pq_solvency,
    "tech.bis_certification": tech_bis_certification,
    "tech.test_report_nabl": tech_test_report_nabl,
    "mii.local_content": mii_local_content,
    "emd.paid_or_exempt": emd_paid_or_exempt,
    "integrity.not_debarred": integrity_not_debarred,
}
