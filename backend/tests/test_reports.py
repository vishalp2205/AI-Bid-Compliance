"""
The PDF compliance report. Uses PyMuPDF (already a dependency, via
app/services/extraction/pdf_reader.py) to read the generated PDF's own text
back out and check it actually contains the bid's data, rather than just
asserting on byte length or content-type.
"""

from __future__ import annotations

import io

import fitz
from fastapi.testclient import TestClient


def _bid_id(client: TestClient, headers: dict, bid_reference: str) -> str:
    resp = client.get("/api/v1/bids", headers=headers)
    return next(b for b in resp.json() if b["bid_reference"] == bid_reference)["id"]


def _pdf_text(pdf_bytes: bytes) -> str:
    doc = fitz.open(stream=io.BytesIO(pdf_bytes), filetype="pdf")
    try:
        return "\n".join(page.get_text() for page in doc)
    finally:
        doc.close()


def test_report_for_an_unevaluated_bid_still_generates(client: TestClient, auth_headers):
    bid_id = _bid_id(client, auth_headers, "BID/MS0133/002")  # never evaluated anywhere in this suite
    resp = client.post(f"/api/v1/bids/{bid_id}/reports", headers=auth_headers)
    assert resp.status_code == 200
    assert resp.headers["content-type"] == "application/pdf"
    assert resp.content.startswith(b"%PDF")
    text = _pdf_text(resp.content)
    assert "not yet been through compliance evaluation" in text


def test_report_for_an_evaluated_bid_contains_the_score_and_rule_results(client: TestClient, auth_headers):
    bid_id = _bid_id(client, auth_headers, "BID/EQ0417/001")  # Kaveri, the clean archetype
    client.post(f"/api/v1/bids/{bid_id}/portal-verifications", json={}, headers=auth_headers)
    client.post(f"/api/v1/bids/{bid_id}/compliance/evaluate", headers=auth_headers)

    resp = client.post(f"/api/v1/bids/{bid_id}/reports", headers=auth_headers)
    assert resp.status_code == 200
    text = _pdf_text(resp.content)
    assert "BID/EQ0417/001" in text
    assert "Kaveri" in text
    assert "Compliance score" in text
    assert "Rule results" in text
    assert "not an official Government of India system" in text.replace("\n", " ")


def test_viewer_can_generate_a_report(client: TestClient, auth_headers, viewer_token):
    bid_id = _bid_id(client, auth_headers, "BID/EQ0417/001")
    resp = client.post(
        f"/api/v1/bids/{bid_id}/reports", headers={"Authorization": f"Bearer {viewer_token}"},
    )
    assert resp.status_code == 200


def test_report_404s_for_an_unknown_bid(client: TestClient, auth_headers):
    resp = client.post("/api/v1/bids/not-a-real-id/reports", headers=auth_headers)
    assert resp.status_code == 404
