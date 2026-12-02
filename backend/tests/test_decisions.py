"""
Officer decisions and rule overrides, exercised through the real HTTP
surface -- same style as test_compliance_api.py. Uses BID/SV0288/001
(Nilgiri Industrial Services, a clean-ish archetype) so these tests don't
depend on state any other test module leaves on BID/EQ0417/004.
"""

from __future__ import annotations

from fastapi.testclient import TestClient


def _bid_id(client: TestClient, headers: dict, bid_reference: str) -> str:
    resp = client.get("/api/v1/bids", headers=headers)
    assert resp.status_code == 200, resp.text
    return next(b for b in resp.json() if b["bid_reference"] == bid_reference)["id"]


def _evaluated_bid_id(client: TestClient, headers: dict, bid_reference: str) -> str:
    bid_id = _bid_id(client, headers, bid_reference)
    client.post(f"/api/v1/bids/{bid_id}/portal-verifications", json={}, headers=headers)
    resp = client.post(f"/api/v1/bids/{bid_id}/compliance/evaluate", headers=headers)
    assert resp.status_code == 200, resp.text
    return bid_id


def test_decision_requires_evaluation_first(client: TestClient, auth_headers):
    bid_id = _bid_id(client, auth_headers, "BID/MS0133/002")  # never evaluated in this test module
    resp = client.post(
        f"/api/v1/bids/{bid_id}/decision", json={"decision": "qualify", "reason": "looks fine"}, headers=auth_headers,
    )
    assert resp.status_code == 409


def test_decision_rejects_a_blank_reason(client: TestClient, auth_headers):
    bid_id = _evaluated_bid_id(client, auth_headers, "BID/SV0288/001")
    resp = client.post(
        f"/api/v1/bids/{bid_id}/decision", json={"decision": "qualify", "reason": "   "}, headers=auth_headers,
    )
    assert resp.status_code == 422


def test_decision_rejects_an_unknown_decision_value(client: TestClient, auth_headers):
    bid_id = _evaluated_bid_id(client, auth_headers, "BID/SV0288/001")
    resp = client.post(
        f"/api/v1/bids/{bid_id}/decision", json={"decision": "approve-it", "reason": "fine"}, headers=auth_headers,
    )
    assert resp.status_code == 422


def test_viewer_cannot_record_a_decision(client: TestClient, auth_headers, viewer_token):
    bid_id = _evaluated_bid_id(client, auth_headers, "BID/SV0288/001")
    resp = client.post(
        f"/api/v1/bids/{bid_id}/decision", json={"decision": "qualify", "reason": "fine"},
        headers={"Authorization": f"Bearer {viewer_token}"},
    )
    assert resp.status_code == 403


def test_record_decision_end_to_end(client: TestClient, auth_headers):
    bid_id = _evaluated_bid_id(client, auth_headers, "BID/SV0288/001")

    resp = client.post(
        f"/api/v1/bids/{bid_id}/decision",
        json={"decision": "qualify", "reason": "All mandatory checks satisfied; officer concurs with the score."},
        headers=auth_headers,
    )
    assert resp.status_code == 200, resp.text
    body = resp.json()
    assert body["decision"] == "qualify"
    assert body["stage"] == "decided"
    assert body["decided_at"] is not None

    get_resp = client.get(f"/api/v1/bids/{bid_id}/decision", headers=auth_headers)
    assert get_resp.status_code == 200
    assert get_resp.json()["decision"] == "qualify"


def test_override_changes_the_score_and_is_reflected_in_the_dashboard(client: TestClient, auth_headers):
    bid_id = _evaluated_bid_id(client, auth_headers, "BID/MS0133/001")  # Adyar Engineering Works
    dashboard = client.get(f"/api/v1/bids/{bid_id}/compliance", headers=auth_headers).json()

    # Find any rule result that is not already a clean PASS to override.
    target = next((r for r in dashboard["rule_results"] if r["effective_outcome"] != "PASS"), None)
    assert target is not None, "expected at least one non-PASS rule result on this archetype"

    override_resp = client.post(
        f"/api/v1/bids/{bid_id}/rule-results/{target['id']}/override",
        json={"outcome": "PASS", "reason": "Officer independently verified this against the physical document."},
        headers=auth_headers,
    )
    assert override_resp.status_code == 200, override_resp.text
    body = override_resp.json()
    assert body["rule_result"]["effective_outcome"] == "PASS"
    assert body["rule_result"]["override_outcome"] == "PASS"

    # Clearing the override reverts effective_outcome to the rule engine's own value.
    clear_resp = client.delete(
        f"/api/v1/bids/{bid_id}/rule-results/{target['id']}/override", headers=auth_headers,
    )
    assert clear_resp.status_code == 200, clear_resp.text
    cleared = clear_resp.json()
    assert cleared["rule_result"]["override_outcome"] is None
    assert cleared["rule_result"]["effective_outcome"] == target["outcome"]


def test_override_requires_a_reason(client: TestClient, auth_headers):
    bid_id = _evaluated_bid_id(client, auth_headers, "BID/SV0288/001")
    rule_results = client.get(f"/api/v1/bids/{bid_id}/compliance", headers=auth_headers).json()["rule_results"]
    rule_result_id = rule_results[0]["id"]

    resp = client.post(
        f"/api/v1/bids/{bid_id}/rule-results/{rule_result_id}/override",
        json={"outcome": "PASS", "reason": ""}, headers=auth_headers,
    )
    assert resp.status_code == 422


def test_override_404s_for_a_rule_result_on_a_different_bid(client: TestClient, auth_headers):
    bid_a = _evaluated_bid_id(client, auth_headers, "BID/SV0288/001")
    bid_b = _evaluated_bid_id(client, auth_headers, "BID/MS0133/001")
    rule_result_from_b = client.get(f"/api/v1/bids/{bid_b}/compliance", headers=auth_headers).json()["rule_results"][0]["id"]

    resp = client.post(
        f"/api/v1/bids/{bid_a}/rule-results/{rule_result_from_b}/override",
        json={"outcome": "PASS", "reason": "should not work"}, headers=auth_headers,
    )
    assert resp.status_code == 404
