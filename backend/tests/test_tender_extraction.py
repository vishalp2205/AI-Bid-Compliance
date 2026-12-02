"""
The LLM+NLP tender-requirement extraction feature: upload a NIT PDF, get
back a draft tender with a proposed requirement set, edit it, lock it.

LLM_PROVIDER is "fixture" in the test environment (see conftest.py's
PORTAL_MODE-style env setup), so extract_requirements() always takes the
heuristic path here -- this is deliberately what these tests exercise, the
same reasoning test_rag.py gives for never installing requirements-ai.txt
in CI: the no-AI-extras path is what most environments actually run, so it
needs real coverage, not just the happy path.
"""

from __future__ import annotations

import io

from fastapi.testclient import TestClient
from reportlab.lib.pagesizes import A4
from reportlab.pdfgen import canvas


def _make_nit_pdf(lines: list[str]) -> bytes:
    buf = io.BytesIO()
    c = canvas.Canvas(buf, pagesize=A4)
    y = 800
    for line in lines:
        c.drawString(50, y, line)
        y -= 20
    c.showPage()
    c.save()
    return buf.getvalue()


_SAMPLE_NIT_LINES = [
    "NOTICE INVITING TENDER",
    "CPCL/2026/EQ/9999 - Supply of Test Equipment",
    "Bidders must furnish Earnest Money Deposit of Rs. 2,00,000 along with the bid.",
    "Average annual turnover of at least Rs. 1,50,00,000 over the last three years.",
    "Banker's solvency certificate of Rs. 50,00,000 is required.",
    "Local content of at least 40% under the Make in India Order applies.",
    "A valid BIS licence for the offered material is mandatory.",
    "Material test certificate from an NABL accredited laboratory is required.",
]


def test_extract_creates_a_draft_tender_with_proposed_requirements(client: TestClient, officer_token: str):
    headers = {"Authorization": f"Bearer {officer_token}"}
    pdf_bytes = _make_nit_pdf(_SAMPLE_NIT_LINES)

    resp = client.post(
        "/api/v1/tenders/extract",
        headers=headers,
        files={"file": ("nit.pdf", pdf_bytes, "application/pdf")},
        data={
            "reference_no": "CPCL/2026/EQ/9999",
            "title": "Supply of Test Equipment",
            "category": "goods",
        },
    )
    assert resp.status_code == 201, resp.text
    body = resp.json()
    assert body["generation_mode"] in ("heuristic", "llm", "llm_failed_fallback_heuristic")

    tender = body["tender"]
    assert tender["reference_no"] == "CPCL/2026/EQ/9999"
    assert tender["is_locked"] is False
    rule_keys = {r["rule_key"] for r in tender["requirements"]}

    # Always-included statutory/integrity checks must be there regardless of
    # what the heuristic regexes found in the text.
    for expected in ("gst.registration_active", "pan.valid_and_linked", "integrity.not_debarred"):
        assert expected in rule_keys

    # The heuristic regexes should have picked up the EMD, turnover, solvency
    # and local-content figures actually present in the sample NIT text.
    assert "emd.paid_or_exempt" in rule_keys
    assert "pq.average_turnover" in rule_keys
    assert "mii.local_content" in rule_keys

    emd_req = next(r for r in tender["requirements"] if r["rule_key"] == "emd.paid_or_exempt")
    assert emd_req["parameters"].get("emd_amount_inr") == 200000.0


def test_extract_rejects_a_duplicate_reference_no(client: TestClient, officer_token: str):
    headers = {"Authorization": f"Bearer {officer_token}"}
    pdf_bytes = _make_nit_pdf(_SAMPLE_NIT_LINES)
    data = {"reference_no": "CPCL/2026/DUP/0001", "title": "Duplicate test"}

    first = client.post(
        "/api/v1/tenders/extract", headers=headers,
        files={"file": ("nit.pdf", pdf_bytes, "application/pdf")}, data=data,
    )
    assert first.status_code == 201, first.text

    second = client.post(
        "/api/v1/tenders/extract", headers=headers,
        files={"file": ("nit.pdf", pdf_bytes, "application/pdf")}, data=data,
    )
    assert second.status_code == 409


def test_extract_rejects_a_non_pdf_file(client: TestClient, officer_token: str):
    headers = {"Authorization": f"Bearer {officer_token}"}
    resp = client.post(
        "/api/v1/tenders/extract", headers=headers,
        files={"file": ("nit.txt", b"not a pdf", "text/plain")},
        data={"reference_no": "CPCL/2026/BAD/0001", "title": "Bad file test"},
    )
    assert resp.status_code == 422


def test_viewer_cannot_extract_a_tender(client: TestClient, viewer_token: str):
    headers = {"Authorization": f"Bearer {viewer_token}"}
    pdf_bytes = _make_nit_pdf(_SAMPLE_NIT_LINES)
    resp = client.post(
        "/api/v1/tenders/extract", headers=headers,
        files={"file": ("nit.pdf", pdf_bytes, "application/pdf")},
        data={"reference_no": "CPCL/2026/VW/0001", "title": "Viewer test"},
    )
    assert resp.status_code == 403


def test_edit_requirement_then_lock_freezes_it(client: TestClient, officer_token: str):
    headers = {"Authorization": f"Bearer {officer_token}"}
    pdf_bytes = _make_nit_pdf(_SAMPLE_NIT_LINES)
    extract_resp = client.post(
        "/api/v1/tenders/extract", headers=headers,
        files={"file": ("nit.pdf", pdf_bytes, "application/pdf")},
        data={"reference_no": "CPCL/2026/LK/0001", "title": "Lock flow test"},
    )
    assert extract_resp.status_code == 201, extract_resp.text
    tender = extract_resp.json()["tender"]
    tender_id = tender["id"]
    req_id = tender["requirements"][0]["id"]

    edit_resp = client.patch(
        f"/api/v1/tenders/{tender_id}/requirements/{req_id}",
        headers=headers, json={"label": "Officer-edited label", "weight": 9.5},
    )
    assert edit_resp.status_code == 200, edit_resp.text
    assert edit_resp.json()["edited_by_officer"] is True
    assert edit_resp.json()["label"] == "Officer-edited label"

    lock_resp = client.post(f"/api/v1/tenders/{tender_id}/lock", headers=headers)
    assert lock_resp.status_code == 200, lock_resp.text
    assert lock_resp.json()["is_locked"] is True

    # Locked tenders reject further edits.
    blocked = client.patch(
        f"/api/v1/tenders/{tender_id}/requirements/{req_id}", headers=headers, json={"label": "too late"},
    )
    assert blocked.status_code == 409


def test_add_requirement_rejects_unknown_rule_key(client: TestClient, officer_token: str):
    headers = {"Authorization": f"Bearer {officer_token}"}
    pdf_bytes = _make_nit_pdf(_SAMPLE_NIT_LINES)
    extract_resp = client.post(
        "/api/v1/tenders/extract", headers=headers,
        files={"file": ("nit.pdf", pdf_bytes, "application/pdf")},
        data={"reference_no": "CPCL/2026/AD/0001", "title": "Add-requirement test"},
    )
    tender_id = extract_resp.json()["tender"]["id"]

    resp = client.post(
        f"/api/v1/tenders/{tender_id}/requirements", headers=headers,
        json={"rule_key": "not.a.real.rule", "category": "statutory", "label": "bogus"},
    )
    assert resp.status_code == 422
