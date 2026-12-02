"""
The audit trail read endpoints. The seeded viewer account is explicitly an
"Internal Audit" persona (seeds/seed_data.py) -- these tests confirm that
role can actually read the trail, which is the point of it existing.
"""

from __future__ import annotations

from fastapi.testclient import TestClient


def _bid_id(client: TestClient, headers: dict, bid_reference: str) -> str:
    resp = client.get("/api/v1/bids", headers=headers)
    return next(b for b in resp.json() if b["bid_reference"] == bid_reference)["id"]


def test_bid_audit_trail_records_portal_verification(client: TestClient, auth_headers):
    bid_id = _bid_id(client, auth_headers, "BID/SV0288/001")
    client.post(f"/api/v1/bids/{bid_id}/portal-verifications", json={}, headers=auth_headers)

    resp = client.get(f"/api/v1/bids/{bid_id}/audit", headers=auth_headers)
    assert resp.status_code == 200, resp.text
    events = resp.json()
    assert any(e["action"] == "portal_verified" for e in events)
    # Most recent first.
    occurred_at = [e["occurred_at"] for e in events]
    assert occurred_at == sorted(occurred_at, reverse=True)


def test_bid_audit_trail_404s_for_an_unknown_bid(client: TestClient, auth_headers):
    resp = client.get("/api/v1/bids/not-a-real-id/audit", headers=auth_headers)
    assert resp.status_code == 404


def test_viewer_can_read_the_audit_trail(client: TestClient, auth_headers, viewer_token):
    bid_id = _bid_id(client, auth_headers, "BID/SV0288/001")
    resp = client.get(
        f"/api/v1/bids/{bid_id}/audit", headers={"Authorization": f"Bearer {viewer_token}"},
    )
    assert resp.status_code == 200


def test_global_audit_log_filters_by_action(client: TestClient, auth_headers):
    bid_id = _bid_id(client, auth_headers, "BID/SV0288/001")
    client.post(f"/api/v1/bids/{bid_id}/portal-verifications", json={}, headers=auth_headers)

    resp = client.get("/api/v1/audit", params={"action": "portal_verified", "limit": 100}, headers=auth_headers)
    assert resp.status_code == 200
    events = resp.json()
    assert events
    assert all(e["action"] == "portal_verified" for e in events)


def test_global_audit_log_filters_by_bid_id(client: TestClient, auth_headers):
    bid_id = _bid_id(client, auth_headers, "BID/SV0288/001")
    resp = client.get("/api/v1/audit", params={"bid_id": bid_id, "limit": 100}, headers=auth_headers)
    assert resp.status_code == 200
    events = resp.json()
    assert events
    assert all(e["bid_id"] == bid_id for e in events)
