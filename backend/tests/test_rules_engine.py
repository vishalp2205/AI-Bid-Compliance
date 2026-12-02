"""
The deterministic rule evaluators.

Built with lightweight SimpleNamespace stand-ins for the ORM rows (same
pattern as tests/test_portals.py) so these run without a database and stay
fast. `EvalContext` only ever reads attributes off what it's given, so a
namespace with the right shape is indistinguishable from a real row.
"""

from __future__ import annotations

import json
from types import SimpleNamespace

from app.models.enums import PortalSource, PortalStatus, RuleOutcome
from app.services.rules.evaluators import EVALUATORS, EvalContext


def _portal(source: PortalSource, status: PortalStatus, **kwargs) -> SimpleNamespace:
    defaults = {
        "source": source.value, "status": status.value, "lookup_key": None,
        "message": None, "fetched_at": None, "raw_response_json": None,
    }
    defaults.update(kwargs)
    return SimpleNamespace(**defaults)


def _field(field_key: str, normalised_value: str, **kwargs) -> SimpleNamespace:
    defaults = {
        "field_key": field_key, "normalised_value": normalised_value, "raw_value": normalised_value,
        "document_id": "doc-1", "page": 1, "quoted_span": normalised_value, "confidence": 0.9,
    }
    defaults.update(kwargs)
    return SimpleNamespace(**defaults)


def _document(doc_type: str, **kwargs) -> SimpleNamespace:
    defaults = {"id": "doc-1", "doc_type": doc_type, "doc_type_confidence": 0.9}
    defaults.update(kwargs)
    return SimpleNamespace(**defaults)


def _ctx(parameters=None, portals=None, fields=None, documents=None, **bidder_kwargs) -> EvalContext:
    bidder_defaults = {"msme_category": None, "is_msme": False}
    bidder_defaults.update(bidder_kwargs)
    bidder = SimpleNamespace(**bidder_defaults)
    portal_by_source = {p.source: p for p in (portals or [])}
    fields_by_key: dict[str, list] = {}
    for f in fields or []:
        fields_by_key.setdefault(f.field_key, []).append(f)
    documents_by_type: dict[str, list] = {}
    for d in documents or []:
        documents_by_type.setdefault(d.doc_type, []).append(d)
    return EvalContext(
        bidder=bidder, parameters=parameters or {}, portal_by_source=portal_by_source,
        fields_by_key=fields_by_key, documents_by_type=documents_by_type,
    )


# -- statutory: GST -----------------------------------------------------------


def test_gst_registration_pass_when_verified():
    ctx = _ctx(portals=[_portal(PortalSource.GSTN, PortalStatus.VERIFIED)])
    result = EVALUATORS["gst.registration_active"](ctx)
    assert result.outcome == RuleOutcome.PASS


def test_gst_registration_fail_when_expired():
    ctx = _ctx(portals=[_portal(PortalSource.GSTN, PortalStatus.EXPIRED, message="cancelled")])
    result = EVALUATORS["gst.registration_active"](ctx)
    assert result.outcome == RuleOutcome.FAIL
    assert "cancelled" in result.reason


def test_gst_registration_needs_review_when_not_yet_verified():
    ctx = _ctx(portals=[])
    result = EVALUATORS["gst.registration_active"](ctx)
    assert result.outcome == RuleOutcome.NEEDS_HUMAN_REVIEW


def test_gst_returns_filed_pass_when_all_periods_filed():
    pv = _portal(
        PortalSource.GSTN, PortalStatus.VERIFIED,
        raw_response_json=json.dumps({"returns_filed_last_6_periods": 6}),
    )
    ctx = _ctx(parameters={"periods": 6}, portals=[pv])
    result = EVALUATORS["gst.returns_filed"](ctx)
    assert result.outcome == RuleOutcome.PASS


def test_gst_returns_filed_fail_matches_vaigai_borderline_archetype():
    """Vaigai Fabricators (fixtures.py) files only 4 of the last 6 periods."""
    pv = _portal(
        PortalSource.GSTN, PortalStatus.VERIFIED,
        raw_response_json=json.dumps({"returns_filed_last_6_periods": 4}),
    )
    ctx = _ctx(parameters={"periods": 6}, portals=[pv])
    result = EVALUATORS["gst.returns_filed"](ctx)
    assert result.outcome in (RuleOutcome.WARN, RuleOutcome.FAIL)
    assert "4" in result.reason


# -- statutory: PAN, Udyam -----------------------------------------------------


def test_pan_mismatch_fails():
    ctx = _ctx(portals=[_portal(PortalSource.PAN, PortalStatus.MISMATCH, message="not the same PAN")])
    result = EVALUATORS["pan.valid_and_linked"](ctx)
    assert result.outcome == RuleOutcome.FAIL


def test_udyam_registration_valid_rejects_wrong_category():
    ctx = _ctx(
        parameters={"allowed_categories": ["micro", "small"]},
        portals=[_portal(PortalSource.UDYAM, PortalStatus.VERIFIED)],
        msme_category="medium",
    )
    result = EVALUATORS["udyam.registration_valid"](ctx)
    assert result.outcome == RuleOutcome.FAIL


def test_udyam_registration_valid_accepts_matching_category():
    ctx = _ctx(
        parameters={"allowed_categories": ["micro", "small"]},
        portals=[_portal(PortalSource.UDYAM, PortalStatus.VERIFIED)],
        msme_category="small",
    )
    result = EVALUATORS["udyam.registration_valid"](ctx)
    assert result.outcome == RuleOutcome.PASS


def test_udyam_name_matches_pan_fails_for_thamirabarani_archetype():
    ctx = _ctx(portals=[_portal(PortalSource.UDYAM, PortalStatus.MISMATCH, message="name differs")])
    result = EVALUATORS["udyam.name_matches_pan"](ctx)
    assert result.outcome == RuleOutcome.FAIL


# -- integrity: the one hard-fail rule that always matters --------------------


def test_integrity_not_debarred_fails_for_active_debarment():
    ctx = _ctx(portals=[_portal(PortalSource.DEBARMENT, PortalStatus.MISMATCH, message="active debarment")])
    result = EVALUATORS["integrity.not_debarred"](ctx)
    assert result.outcome == RuleOutcome.FAIL


def test_integrity_not_debarred_passes_with_no_record():
    ctx = _ctx(portals=[_portal(PortalSource.DEBARMENT, PortalStatus.VERIFIED)])
    result = EVALUATORS["integrity.not_debarred"](ctx)
    assert result.outcome == RuleOutcome.PASS


# -- tender PQ / financial: answered from extracted document fields -----------


def test_pq_average_turnover_needs_review_without_a_document():
    ctx = _ctx(parameters={"min_average_turnover_inr": 50_000_000})
    result = EVALUATORS["pq.average_turnover"](ctx)
    assert result.outcome == RuleOutcome.NEEDS_HUMAN_REVIEW


def test_pq_average_turnover_fails_below_threshold():
    ctx = _ctx(
        parameters={"min_average_turnover_inr": 67_500_000},
        fields=[_field("turnover_inr", "62000000")],
    )
    result = EVALUATORS["pq.average_turnover"](ctx)
    assert result.outcome == RuleOutcome.FAIL


def test_pq_average_turnover_passes_above_threshold():
    ctx = _ctx(
        parameters={"min_average_turnover_inr": 67_500_000},
        fields=[_field("turnover_inr", "82000000")],
    )
    result = EVALUATORS["pq.average_turnover"](ctx)
    assert result.outcome == RuleOutcome.PASS


def test_emd_paid_or_exempt_passes_for_msme_exemption():
    from app.models.enums import DocumentType

    ctx = _ctx(
        parameters={"emd_amount_inr": 48000},
        documents=[_document(DocumentType.EMD_EXEMPTION_PROOF.value)],
        is_msme=True,
    )
    result = EVALUATORS["emd.paid_or_exempt"](ctx)
    assert result.outcome == RuleOutcome.PASS


def test_emd_paid_or_exempt_fails_with_no_instrument_and_no_exemption():
    ctx = _ctx(parameters={"emd_amount_inr": 450000})
    result = EVALUATORS["emd.paid_or_exempt"](ctx)
    assert result.outcome == RuleOutcome.FAIL


def test_mii_local_content_fails_below_threshold():
    ctx = _ctx(parameters={"min_local_content_pct": 50}, fields=[_field("local_content_pct", "35")])
    result = EVALUATORS["mii.local_content"](ctx)
    assert result.outcome == RuleOutcome.FAIL


def test_tech_test_report_nabl_fails_when_no_document_uploaded():
    ctx = _ctx()
    result = EVALUATORS["tech.test_report_nabl"](ctx)
    assert result.outcome == RuleOutcome.FAIL


def test_unregistered_rule_key_routes_to_needs_human_review():
    """engine.py, not evaluators.py, is responsible for this fallback --
    covered again end to end in test_rules_engine via the engine module."""
    assert "no.such.rule" not in EVALUATORS
