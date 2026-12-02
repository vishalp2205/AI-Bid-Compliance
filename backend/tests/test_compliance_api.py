"""
End-to-end tests for the Phase 3 compliance API: portal verification (Phase
2, already tested elsewhere) feeding the rules engine, scoring, and the AI
recommendation endpoint, exercised through the real HTTP surface.

BID/EQ0417/004 is Coromandel Heavy Fabrication -- the seeded debarment
archetype (see services/portals/fixtures.py) -- used here because it is the
one case where the expected outcome (CRITICAL risk, a hard-fail rule result,
an AI-suggested "disqualify") is unambiguous regardless of which other
checks are still NEEDS_HUMAN_REVIEW for lack of uploaded documents.
"""

from __future__ import annotations

from fastapi.testclient import TestClient


def _bid_id(client: TestClient, headers: dict, bid_reference: str) -> str:
    resp = client.get("/api/v1/bids", headers=headers)
    assert resp.status_code == 200, resp.text
    match = next(b for b in resp.json() if b["bid_reference"] == bid_reference)
    return match["id"]


def test_evaluate_requires_officer_role(client: TestClient, auth_headers, viewer_token):
    bid_id = _bid_id(client, auth_headers, "BID/EQ0417/004")
    resp = client.post(
        f"/api/v1/bids/{bid_id}/compliance/evaluate",
        headers={"Authorization": f"Bearer {viewer_token}"},
    )
    assert resp.status_code == 403


def test_recommendation_requires_evaluation_first(client: TestClient, auth_headers):
    bid_id = _bid_id(client, auth_headers, "BID/SV0288/002")  # never evaluated in this test module
    resp = client.post(f"/api/v1/bids/{bid_id}/compliance/recommendation", headers=auth_headers)
    assert resp.status_code == 409


def test_debarred_bidder_is_critical_risk_end_to_end(client: TestClient, auth_headers):
    bid_id = _bid_id(client, auth_headers, "BID/EQ0417/004")

    # Portal verification must run before the integrity rule has anything to check.
    verify_resp = client.post(f"/api/v1/bids/{bid_id}/portal-verifications", json={}, headers=auth_headers)
    assert verify_resp.status_code == 200, verify_resp.text

    eval_resp = client.post(f"/api/v1/bids/{bid_id}/compliance/evaluate", headers=auth_headers)
    assert eval_resp.status_code == 200, eval_resp.text
    body = eval_resp.json()

    assert body["score"]["risk_level"] == "critical"
    assert body["score"]["risk_override_reason"] is not None

    debarment_result = next(r for r in body["rule_results"] if r["rule_key"] == "integrity.not_debarred")
    assert debarment_result["outcome"] == "FAIL"
    assert debarment_result["is_hard_fail"] is True
    assert debarment_result["evidence"]  # evidence list is non-empty

    rec_resp = client.post(f"/api/v1/bids/{bid_id}/compliance/recommendation", headers=auth_headers)
    assert rec_resp.status_code == 200, rec_resp.text
    rec = rec_resp.json()
    assert rec["ai_suggested_decision"] == "disqualify"
    assert rec["generation_mode"] == "template"  # no ANTHROPIC_API_KEY in the test environment

    dashboard_resp = client.get(f"/api/v1/bids/{bid_id}/compliance", headers=auth_headers)
    assert dashboard_resp.status_code == 200, dashboard_resp.text
    dashboard = dashboard_resp.json()
    assert dashboard["score"]["risk_level"] == "critical"
    assert dashboard["recommendation"]["ai_suggested_decision"] == "disqualify"
    assert any(r["rule_key"] == "integrity.not_debarred" for r in dashboard["pending_requirements"])


def test_viewer_can_read_the_dashboard(client: TestClient, auth_headers, viewer_token):
    bid_id = _bid_id(client, auth_headers, "BID/EQ0417/004")
    client.post(f"/api/v1/bids/{bid_id}/portal-verifications", json={}, headers=auth_headers)
    client.post(f"/api/v1/bids/{bid_id}/compliance/evaluate", headers=auth_headers)

    resp = client.get(
        f"/api/v1/bids/{bid_id}/compliance", headers={"Authorization": f"Bearer {viewer_token}"}
    )
    assert resp.status_code == 200


def test_rule_pack_endpoint_lists_the_integrity_hard_fail(client: TestClient, auth_headers):
    resp = client.get("/api/v1/rules/pack", headers=auth_headers)
    assert resp.status_code == 200
    body = resp.json()
    assert body["rules"]["integrity.not_debarred"]["hard_fail"] is True
