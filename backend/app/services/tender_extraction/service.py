"""
Reads a NIT (Notice Inviting Tender) document's text and proposes a draft
set of TenderRequirement rows -- the "LLM + NLP automatically extracts
tender requirements" feature.

Two tiers, same graceful-degradation contract as the rest of this codebase
(see services/llm/client.py, services/rag/service.py):

  1. LLM tier: sends the NIT text plus the fixed rule catalogue (see
     catalog.py) to the configured model and asks for a strict JSON array
     naming which rule_keys apply and their tender-specific parameters,
     with a short quoted source span for provenance. Whatever the model
     proposes is validated against the catalogue -- an unknown rule_key or
     malformed entry is dropped, never persisted.
  2. NLP/heuristic tier: always runs, and is what a demo running with no LLM
     configured actually sees. Every "always_include" rule (GST, PAN, ITR,
     MCA, EMD, debarment -- the checks essentially every tender needs) is
     proposed by default; then regex patterns over the NIT text look for
     turnover, EMD, solvency and local-content figures to fill in
     parameters and add the matching optional rules when a figure is found.

Either tier's output is a proposal an officer edits before a tender is
locked -- see TenderRequirement.edited_by_officer. The LLM/heuristic never
writes directly to a locked tender.
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass, field

from app.core.config import settings
from app.core.logging import get_logger
from app.services.llm.client import call_llm
from app.services.tender_extraction.catalog import ALWAYS_INCLUDE_KEYS, RULE_CATALOG

log = get_logger(__name__)

# Cap what actually reaches the model -- NITs can run to dozens of pages, and
# the requirements that matter (turnover, EMD, local content, PQ criteria)
# are almost always in the eligibility/PQ section, not the boilerplate.
_MAX_PROMPT_CHARS = 12_000


@dataclass
class ProposedRequirement:
    rule_key: str
    category: str
    label: str
    is_mandatory: bool
    weight: float
    parameters: dict = field(default_factory=dict)
    source_page: int | None = None
    source_quote: str | None = None
    extraction_confidence: float | None = None


@dataclass
class ExtractionResult:
    requirements: list[ProposedRequirement]
    generation_mode: str  # "llm" | "heuristic" | "llm_failed_fallback_heuristic"


# ---------------------------------------------------------------------------
# Heuristic tier -- always runs, no key/network required
# ---------------------------------------------------------------------------

_MONEY_RE = re.compile(
    r"(?:rs\.?|inr|rupees)\s*([\d,]+(?:\.\d+)?)\s*(lakh|lakhs|crore|crores)?", re.IGNORECASE
)
_PCT_RE = re.compile(r"(\d{1,3}(?:\.\d+)?)\s*%")


def _parse_money_inr(text_window: str) -> float | None:
    m = _MONEY_RE.search(text_window)
    if not m:
        return None
    try:
        value = float(m.group(1).replace(",", ""))
    except ValueError:
        return None
    unit = (m.group(2) or "").lower()
    if unit.startswith("lakh"):
        value *= 100_000
    elif unit.startswith("crore"):
        value *= 10_000_000
    return value


def _find_window(text: str, *keywords: str, span: int = 160) -> str | None:
    lower = text.lower()
    for kw in keywords:
        idx = lower.find(kw.lower())
        if idx != -1:
            start = max(0, idx - 20)
            return text[start : idx + span]
    return None


def _always_include_proposal(key: str, nit_text: str, *, confidence: float) -> ProposedRequirement:
    """Build the proposal for one always-include rule_key, filling in
    whatever its parameters regex can find in the NIT text.

    Shared by the heuristic tier (below) and by extract_requirements()'s
    LLM-path backfill: when the model omits a mandatory rule, or -- as
    actually happened with a local 8B model in testing -- proposes it under
    a slightly misspelled rule_key ("emdt.paid_or_exempt" instead of
    "emd.paid_or_exempt") that gets dropped as unknown, the backfill used to
    just re-add the rule with empty parameters. That silently threw away
    real figures (like the EMD amount) that the regex could still find in
    the text right there. Routing the backfill through this same function
    means a mistyped LLM key degrades to "the heuristic's version of this
    rule", not to "this rule with no numbers filled in at all."
    """
    spec = RULE_CATALOG[key]
    params: dict = {}
    if "periods" in spec.parameter_keys:
        params["periods"] = 6
    if "years" in spec.parameter_keys:
        params["years"] = 3
    if key == "emd.paid_or_exempt":
        window = _find_window(nit_text, "earnest money", "emd")
        amount = _parse_money_inr(window) if window else None
        if amount:
            params["emd_amount_inr"] = amount
    return ProposedRequirement(
        rule_key=key, category=spec.category, label=spec.default_label,
        is_mandatory=True, weight=spec.default_weight, parameters=params,
        source_quote=None, extraction_confidence=confidence,
    )


def _heuristic_extract(nit_text: str) -> list[ProposedRequirement]:
    proposals: list[ProposedRequirement] = [
        _always_include_proposal(key, nit_text, confidence=0.4) for key in ALWAYS_INCLUDE_KEYS
    ]

    turnover_window = _find_window(nit_text, "average annual turnover", "annual turnover")
    turnover_amount = _parse_money_inr(turnover_window) if turnover_window else None
    if turnover_amount:
        spec = RULE_CATALOG["pq.average_turnover"]
        proposals.append(ProposedRequirement(
            rule_key="pq.average_turnover", category=spec.category,
            label=f"Average annual turnover of at least Rs. {turnover_amount:,.0f}",
            is_mandatory=True, weight=spec.default_weight,
            parameters={"min_average_turnover_inr": turnover_amount, "years": 3},
            source_quote=turnover_window.strip() if turnover_window else None,
            extraction_confidence=0.45,
        ))

    solvency_window = _find_window(nit_text, "solvency certificate", "solvency")
    solvency_amount = _parse_money_inr(solvency_window) if solvency_window else None
    if solvency_amount:
        spec = RULE_CATALOG["pq.solvency"]
        proposals.append(ProposedRequirement(
            rule_key="pq.solvency", category=spec.category,
            label=f"Banker's solvency certificate of at least Rs. {solvency_amount:,.0f}",
            is_mandatory=True, weight=spec.default_weight,
            parameters={"min_solvency_inr": solvency_amount, "max_age_months": 12},
            source_quote=solvency_window.strip() if solvency_window else None,
            extraction_confidence=0.4,
        ))

    local_content_window = _find_window(nit_text, "local content", "make in india")
    pct_match = _PCT_RE.search(local_content_window) if local_content_window else None
    if pct_match:
        pct = float(pct_match.group(1))
        spec = RULE_CATALOG["mii.local_content"]
        proposals.append(ProposedRequirement(
            rule_key="mii.local_content", category=spec.category,
            label=f"Local content declaration of at least {pct:.0f}% under the Make in India Order",
            is_mandatory=True, weight=spec.default_weight,
            parameters={"min_local_content_pct": pct},
            source_quote=local_content_window.strip(), extraction_confidence=0.45,
        ))

    if _find_window(nit_text, "bis licence", "bis license", "is 4503", "bureau of indian standards"):
        spec = RULE_CATALOG["tech.bis_certification"]
        proposals.append(ProposedRequirement(
            rule_key="tech.bis_certification", category=spec.category, label=spec.default_label,
            is_mandatory=True, weight=spec.default_weight, extraction_confidence=0.35,
        ))

    if _find_window(nit_text, "nabl", "test report", "test certificate"):
        spec = RULE_CATALOG["tech.test_report_nabl"]
        proposals.append(ProposedRequirement(
            rule_key="tech.test_report_nabl", category=spec.category, label=spec.default_label,
            is_mandatory=True, weight=spec.default_weight, extraction_confidence=0.35,
        ))

    if _find_window(nit_text, "epfo", "provident fund"):
        spec = RULE_CATALOG["epfo.registration_active"]
        proposals.append(ProposedRequirement(
            rule_key="epfo.registration_active", category=spec.category, label=spec.default_label,
            is_mandatory=True, weight=spec.default_weight, extraction_confidence=0.35,
        ))

    if _find_window(nit_text, "esic", "employees' state insurance"):
        spec = RULE_CATALOG["esic.registration_active"]
        proposals.append(ProposedRequirement(
            rule_key="esic.registration_active", category=spec.category, label=spec.default_label,
            is_mandatory=True, weight=spec.default_weight, extraction_confidence=0.35,
        ))

    if _find_window(nit_text, "udyam", "msme"):
        spec = RULE_CATALOG["udyam.registration_valid"]
        proposals.append(ProposedRequirement(
            rule_key="udyam.registration_valid", category=spec.category, label=spec.default_label,
            is_mandatory=False, weight=spec.default_weight,
            parameters={"allowed_categories": ["micro", "small", "medium"]},
            extraction_confidence=0.3,
        ))

    return proposals


# ---------------------------------------------------------------------------
# LLM tier
# ---------------------------------------------------------------------------

def _build_prompt(nit_text: str) -> str:
    catalogue_desc = "\n".join(
        f"- {key}: {spec.what_it_checks}"
        + (f" (parameters: {', '.join(spec.parameter_keys)})" if spec.parameter_keys else "")
        for key, spec in RULE_CATALOG.items()
    )
    return (
        "You are extracting checkable eligibility requirements from an Indian government "
        "tender notice (NIT) for a public-sector procurement compliance system.\n\n"
        "Below is a fixed catalogue of the ONLY checks this system knows how to evaluate. "
        "Read the tender text and decide which of these checks apply to THIS tender, and "
        "extract the specific numeric thresholds this tender states.\n\n"
        f"CATALOGUE:\n{catalogue_desc}\n\n"
        "IMPORTANT: copy each rule_key EXACTLY character-for-character from the "
        "catalogue above -- do not abbreviate, pluralise, or otherwise alter it. An "
        "unrecognised rule_key will simply be discarded.\n\n"
        "Respond with ONLY a JSON array (no prose, no markdown fences). Each element:\n"
        '{"rule_key": "<one of the catalogue keys above>", '
        '"label": "<short human-readable statement of this specific requirement>", '
        '"is_mandatory": true|false, '
        '"parameters": {<only the parameter keys the catalogue lists for this rule_key, '
        'as numbers where applicable>}, '
        '"source_quote": "<the exact sentence or phrase from the tender text this came from, '
        'max 200 characters>"}\n\n'
        "Only propose a rule_key if the tender text gives clear grounds for it (a statutory "
        "check like GST/PAN/debarment can be included even without an explicit sentence -- "
        "these are always required by law -- but a specific numeric requirement like turnover, "
        "EMD or local content MUST be grounded in an actual quoted figure from the text).\n\n"
        f"TENDER TEXT:\n{nit_text[:_MAX_PROMPT_CHARS]}"
    )


def _parse_llm_response(raw: str) -> list[ProposedRequirement]:
    text = raw.strip()
    # Models sometimes wrap JSON in a markdown fence despite instructions; strip it.
    if text.startswith("```"):
        text = re.sub(r"^```[a-zA-Z]*\n?", "", text)
        text = re.sub(r"\n?```$", "", text)

    data = json.loads(text)  # let malformed JSON raise -- caller falls back to heuristic
    if not isinstance(data, list):
        raise ValueError("Expected a JSON array")

    proposals: list[ProposedRequirement] = []
    for item in data:
        if not isinstance(item, dict):
            continue
        rule_key = item.get("rule_key")
        spec = RULE_CATALOG.get(rule_key)
        if spec is None:
            log.warning("tender_extraction_unknown_rule_key", extra={"rule_key": rule_key})
            continue
        params = item.get("parameters") or {}
        if not isinstance(params, dict):
            params = {}
        params = {k: v for k, v in params.items() if k in spec.parameter_keys}

        proposals.append(ProposedRequirement(
            rule_key=rule_key, category=spec.category,
            label=str(item.get("label") or spec.default_label)[:500],
            is_mandatory=bool(item.get("is_mandatory", True)),
            weight=spec.default_weight, parameters=params,
            source_quote=(str(item.get("source_quote"))[:400] if item.get("source_quote") else None),
            extraction_confidence=0.85,
        ))
    return proposals


def extract_requirements(nit_text: str) -> ExtractionResult:
    """The one entry point the tenders router calls."""
    heuristic = _heuristic_extract(nit_text)

    if settings.LLM_PROVIDER not in ("anthropic", "ollama"):
        return ExtractionResult(requirements=heuristic, generation_mode="heuristic")
    if settings.LLM_PROVIDER == "anthropic" and not settings.ANTHROPIC_API_KEY:
        return ExtractionResult(requirements=heuristic, generation_mode="heuristic")

    raw = call_llm(_build_prompt(nit_text), max_tokens=1800)
    if raw is None:
        return ExtractionResult(requirements=heuristic, generation_mode="heuristic")

    try:
        llm_proposals = _parse_llm_response(raw)
    except (ValueError, TypeError) as exc:
        log.warning("tender_extraction_llm_unparseable", extra={"reason": type(exc).__name__})
        return ExtractionResult(requirements=heuristic, generation_mode="llm_failed_fallback_heuristic")

    if not llm_proposals:
        return ExtractionResult(requirements=heuristic, generation_mode="llm_failed_fallback_heuristic")

    # Always-include statutory/integrity checks are guaranteed even if the
    # model omitted one -- these are not optional in Indian public procurement.
    seen = {p.rule_key for p in llm_proposals}
    for key in ALWAYS_INCLUDE_KEYS:
        if key not in seen:
            llm_proposals.append(_always_include_proposal(key, nit_text, confidence=0.5))

    return ExtractionResult(requirements=llm_proposals, generation_mode="llm")
