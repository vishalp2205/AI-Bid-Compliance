"""
The dashboard summary endpoint: the four headline tiles plus the review
queue. Uses BID/EQ0417/002, the one seeded bid no other test module
touches, so these assertions are about *deltas* this test itself causes,
not fragile against whatever earlier test modules have already done to the
shared session-scoped database (see conftest.py).
"""

from __future__ import annotations

from fastapi.testclient import TestClient


def _bid_id(client: TestClient, headers: dict, bid_reference: str) -> str:
    resp = client.get("/api/v1/bids", headers=headers)
    return next(b for b in resp.json() if b["bid_reference"] == bid_reference)["id"]


def test_dashboard_summary_reflects_a_freshly_evaluated_bid(client: TestClient, auth_headers):
    bid_id = _bid_id(client, auth_headers, "BID/EQ0417/002")
    before = client.get("/api/v1/dashboard/summary", headers=auth_headers)
    assert before.status_code == 200, before.text
    before = before.json()

    verify_resp = client.post(f"/api/v1/bids/{bid_id}/portal-verifications", json={}, headers=auth_headers)
    assert verify_resp.status_code == 200, verify_resp.text
    eval_resp = client.post(f"/api/v1/bids/{bid_id}/compliance/evaluate", headers=auth_headers)
    assert eval_resp.status_code == 200, eval_resp.text

    after = client.get("/api/v1/dashboard/summary", headers=auth_headers).json()

    assert after["awaiting_verification"] == before["awaiting_verification"] - 1
    assert after["checks_automated_today"] > before["checks_automated_today"]
    assert any(item["id"] == bid_id for item in after["bids_awaiting_review"])


def test_dashboard_summary_queue_orders_by_risk_severity(client: TestClient, auth_headers):
    # BID/EQ0417/004 (Coromandel Heavy Fabrication) is the seeded debarment
    # archetype -- always CRITICAL regardless of score. Re-running
    # verification/evaluation on it is idempotent even if an earlier test
    # module already did.
    bid_id = _bid_id(client, auth_headers, "BID/EQ0417/004")
    client.post(f"/api/v1/bids/{bid_id}/portal-verifications", json={}, headers=auth_headers)
    client.post(f"/api/v1/bids/{bid_id}/compliance/evaluate", headers=auth_headers)

    queue = client.get("/api/v1/dashboard/summary", headers=auth_headers).json()["bids_awaiting_review"]
    risk_rank = {"critical": 0, "high": 1, "medium": 2, "low": 3, None: 4}
    ranks = [risk_rank[item["risk_level"]] for item in queue]
    assert ranks == sorted(ranks)
    assert any(item["id"] == bid_id and item["risk_level"] == "critical" for item in queue)


def test_viewer_can_read_the_dashboard_summary(client: TestClient, auth_headers, viewer_token):
    resp = client.get("/api/v1/dashboard/summary", headers={"Authorization": f"Bearer {viewer_token}"})
    assert resp.status_code == 200
