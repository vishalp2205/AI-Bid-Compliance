"""
The fixed catalogue of checkable requirements the extraction step is allowed
to propose.

The rules engine (services/rules/evaluators.py) only knows how to evaluate
these 17 rule_keys -- so "LLM extracts tender requirements" cannot mean
"the LLM invents arbitrary new checks." It means: given a NIT's free text,
decide which of these known, pre-built checks apply to *this* tender, and
fill in the tender-specific numbers (turnover threshold, EMD amount, local
content percentage, ...). Any rule_key the model proposes that isn't in this
catalogue is dropped rather than persisted -- see service.py.

This mirrors the same design note already in pack.yaml: "everything
tender-specific (label, weight, thresholds) lives on TenderRequirement,
seeded per tender." This module is the schema for that per-tender data.
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class RuleSpec:
    rule_key: str
    category: str  # ComplianceCategory value
    default_label: str
    what_it_checks: str  # shown to the LLM so it can judge applicability
    parameter_keys: tuple[str, ...] = ()  # names the LLM should fill in `parameters`
    default_weight: float = 2.0
    always_include: bool = False  # standard statutory/integrity checks every tender needs


RULE_CATALOG: dict[str, RuleSpec] = {
    "gst.registration_active": RuleSpec(
        "gst.registration_active", "statutory",
        "GST registration active on the bid due date",
        "Bidder holds an active GST registration.",
        always_include=True, default_weight=3.0,
    ),
    "gst.returns_filed": RuleSpec(
        "gst.returns_filed", "statutory",
        "GSTR-3B filed for the required recent tax periods",
        "Bidder has filed GST returns (GSTR-3B) for a recent number of tax periods.",
        parameter_keys=("periods",), always_include=True, default_weight=2.0,
    ),
    "pan.valid_and_linked": RuleSpec(
        "pan.valid_and_linked", "statutory",
        "PAN valid and consistent with the GSTIN",
        "Bidder's PAN is valid and matches the PAN embedded in their GSTIN.",
        always_include=True, default_weight=3.0,
    ),
    "itr.filed_recent": RuleSpec(
        "itr.filed_recent", "statutory",
        "Income tax returns filed for the required recent assessment years",
        "Bidder has filed income tax returns for a number of recent assessment years.",
        parameter_keys=("years",), always_include=True, default_weight=2.0,
    ),
    "mca.company_active": RuleSpec(
        "mca.company_active", "statutory",
        "Company status 'Active' on MCA21",
        "If the bidder is a registered company, its MCA21 status is Active.",
        always_include=True, default_weight=1.5,
    ),
    "udyam.registration_valid": RuleSpec(
        "udyam.registration_valid", "statutory",
        "Valid Udyam (MSME) registration in an allowed category",
        "Applies only when the tender is MSME-reserved or gives MSME preference: bidder's Udyam "
        "registration is valid and in an allowed enterprise category (micro/small/medium).",
        parameter_keys=("allowed_categories",), default_weight=3.0,
    ),
    "udyam.name_matches_pan": RuleSpec(
        "udyam.name_matches_pan", "statutory",
        "Udyam registered name matches the PAN record",
        "The enterprise name on the Udyam certificate matches the bidder's PAN record.",
        default_weight=1.5,
    ),
    "epfo.registration_active": RuleSpec(
        "epfo.registration_active", "statutory",
        "EPFO registration active",
        "Applies when the tender requires EPFO compliance (typically services/manpower "
        "contracts): bidder's EPFO establishment is active with contributions filed.",
        default_weight=2.0,
    ),
    "esic.registration_active": RuleSpec(
        "esic.registration_active", "statutory",
        "ESIC registration active",
        "Applies when the tender requires ESIC compliance (typically services/manpower "
        "contracts): bidder's ESIC registration is active.",
        default_weight=2.0,
    ),
    "pq.average_turnover": RuleSpec(
        "pq.average_turnover", "tender_pq",
        "Minimum average annual turnover over the specified years",
        "Bidder's average annual financial turnover over a stated number of recent financial "
        "years meets a minimum rupee threshold. Look for a stated turnover figure and the "
        "financial years it covers.",
        parameter_keys=("min_average_turnover_inr", "years"), default_weight=4.0,
    ),
    "pq.past_experience": RuleSpec(
        "pq.past_experience", "tender_pq",
        "Minimum past supply/work experience",
        "Bidder has executed at least a minimum number of similar orders of at least a minimum "
        "value within a lookback period (work orders / completion certificates).",
        parameter_keys=("min_order_value_inr", "min_orders", "lookback_years"), default_weight=4.0,
    ),
    "pq.solvency": RuleSpec(
        "pq.solvency", "tender_pq",
        "Minimum banker's solvency certificate",
        "Bidder must furnish a banker's solvency certificate for at least a minimum rupee "
        "amount, issued within a recent number of months.",
        parameter_keys=("min_solvency_inr", "max_age_months"), default_weight=2.0,
    ),
    "tech.bis_certification": RuleSpec(
        "tech.bis_certification", "technical",
        "Valid BIS licence for the offered material/product",
        "Applies to tenders for BIS-regulated goods: bidder holds a valid BIS licence for the "
        "specific grade/product offered.",
        default_weight=3.0,
    ),
    "tech.test_report_nabl": RuleSpec(
        "tech.test_report_nabl", "technical",
        "Material/product test report from an NABL-accredited laboratory",
        "Applies to tenders requiring lab-tested materials: bidder submits a test report from "
        "an NABL-accredited laboratory.",
        default_weight=2.0,
    ),
    "mii.local_content": RuleSpec(
        "mii.local_content", "technical",
        "Minimum local content under the Make in India / Public Procurement Order",
        "Bidder's declared local content percentage meets the minimum threshold stated in the "
        "tender under the Public Procurement (Preference to Make in India) Order.",
        parameter_keys=("min_local_content_pct",), default_weight=3.0,
    ),
    "emd.paid_or_exempt": RuleSpec(
        "emd.paid_or_exempt", "financial_instrument",
        "EMD furnished, or a valid MSME/Startup exemption claimed",
        "Bidder furnishes an Earnest Money Deposit instrument of the stated amount, or claims a "
        "valid MSME/Startup India exemption from it. Look for a stated EMD amount.",
        parameter_keys=("emd_amount_inr",), always_include=True, default_weight=3.0,
    ),
    "integrity.not_debarred": RuleSpec(
        "integrity.not_debarred", "integrity",
        "Not debarred or blacklisted by any procuring entity",
        "Bidder must not be currently debarred or blacklisted by any government procuring "
        "entity. This is a standard integrity check on every tender.",
        always_include=True, default_weight=5.0,
    ),
}

ALWAYS_INCLUDE_KEYS: tuple[str, ...] = tuple(
    key for key, spec in RULE_CATALOG.items() if spec.always_include
)
