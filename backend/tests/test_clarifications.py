"""
The clarification-request lifecycle: draft -> (edit) -> send -> respond ->
close. No ANTHROPIC_API_KEY is configured in the test environment, so every
draft here is the deterministic template (see services/llm/client.py) --
that's the path worth testing, since it's what actually runs without a key.
"""

from __future__ import annotations

from fastapi.testclient import TestClient


def _bid_id(client: TestClient, headers: dict, bid_reference: str) -> str:
    resp = client.get("/api/v1/bids", headers=headers)
    return next(b for b in resp.json() if b["bid_reference"] == bid_reference)["id"]


def _rule_result_id(client: TestClient, headers: dict, bid_id: str) -> str:
    client.post(f"/api/v1/bids/{bid_id}/portal-verifications", json={}, headers=headers)
    eval_resp = client.post(f"/api/v1/bids/{bid_id}/compliance/evaluate", headers=headers)
    return eval_resp.json()["rule_results"][0]["id"]


def test_draft_requires_officer_role(client: TestClient, auth_headers, viewer_token):
    bid_id = _bid_id(client, auth_headers, "BID/EQ0417/003")
    rule_result_id = _rule_result_id(client, auth_headers, bid_id)
    resp = client.post(
        f"/api/v1/bids/{bid_id}/clarifications", json={"rule_result_id": rule_result_id},
        headers={"Authorization": f"Bearer {viewer_token}"},
    )
    assert resp.status_code == 403


def test_draft_send_respond_close_lifecycle(client: TestClient, auth_headers):
    bid_id = _bid_id(client, auth_headers, "BID/EQ0417/003")
    rule_result_id = _rule_result_id(client, auth_headers, bid_id)

    draft_resp = client.post(
        f"/api/v1/bids/{bid_id}/clarifications", json={"rule_result_id": rule_result_id}, headers=auth_headers,
    )
    assert draft_resp.status_code == 200, draft_resp.text
    clarification = draft_resp.json()
    assert clarification["status"] == "draft"
    assert clarification["subject"]
    assert clarification["body"]
    clarification_id = clarification["id"]

    # Editing a draft.
    patch_resp = client.patch(
        f"/api/v1/bids/{bid_id}/clarifications/{clarification_id}",
        json={"body": "Edited body text requesting the missing certificate."}, headers=auth_headers,
    )
    assert patch_resp.status_code == 200
    assert "Edited body text" in patch_resp.json()["body"]

    # Responding before sending is invalid.
    early_respond = client.post(
        f"/api/v1/bids/{bid_id}/clarifications/{clarification_id}/respond",
        json={"response_text": "too early"}, headers=auth_headers,
    )
    assert early_respond.status_code == 409

    # Send it.
    send_resp = client.post(f"/api/v1/bids/{bid_id}/clarifications/{clarification_id}/send", headers=auth_headers)
    assert send_resp.status_code == 200, send_resp.text
    sent = send_resp.json()
    assert sent["status"] == "sent"
    assert sent["sent_at"] is not None
    assert sent["due_by"] is not None

    # Editing after sending is no longer allowed.
    late_patch = client.patch(
        f"/api/v1/bids/{bid_id}/clarifications/{clarification_id}",
        json={"body": "too late"}, headers=auth_headers,
    )
    assert late_patch.status_code == 409

    # Sending again is invalid.
    resend_resp = client.post(f"/api/v1/bids/{bid_id}/clarifications/{clarification_id}/send", headers=auth_headers)
    assert resend_resp.status_code == 409

    # Record the bidder's response.
    respond_resp = client.post(
        f"/api/v1/bids/{bid_id}/clarifications/{clarification_id}/respond",
        json={"response_text": "Please find the attached BIS certificate."}, headers=auth_headers,
    )
    assert respond_resp.status_code == 200, respond_resp.text
    responded = respond_resp.json()
    assert responded["status"] == "responded"
    assert responded["response_text"] == "Please find the attached BIS certificate."

    # Close it.
    close_resp = client.post(f"/api/v1/bids/{bid_id}/clarifications/{clarification_id}/close", headers=auth_headers)
    assert close_resp.status_code == 200
    assert close_resp.json()["status"] == "closed"

    # Listing reflects the final state.
    list_resp = client.get(f"/api/v1/bids/{bid_id}/clarifications", headers=auth_headers)
    assert list_resp.status_code == 200
    assert any(c["id"] == clarification_id and c["status"] == "closed" for c in list_resp.json())


def test_response_text_cannot_be_blank(client: TestClient, auth_headers):
    bid_id = _bid_id(client, auth_headers, "BID/SV0288/001")
    rule_result_id = _rule_result_id(client, auth_headers, bid_id)
    clarification_id = client.post(
        f"/api/v1/bids/{bid_id}/clarifications", json={"rule_result_id": rule_result_id}, headers=auth_headers,
    ).json()["id"]
    client.post(f"/api/v1/bids/{bid_id}/clarifications/{clarification_id}/send", headers=auth_headers)

    resp = client.post(
        f"/api/v1/bids/{bid_id}/clarifications/{clarification_id}/respond",
        json={"response_text": "   "}, headers=auth_headers,
    )
    assert resp.status_code == 422
