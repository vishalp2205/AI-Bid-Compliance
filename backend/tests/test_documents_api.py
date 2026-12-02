"""Integration tests for the documents API: upload through extraction,
page rendering, reclassify, delete, and the role/format negative paths."""

from __future__ import annotations

from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.bid import Bid

_DEMO_PDF = Path(__file__).resolve().parent.parent / "seeds" / "demo_docs" / "BID_EQ0417_001" / "gst_registration.pdf"


@pytest.fixture
def bid_id(db: Session) -> str:
    bid = db.scalars(select(Bid)).first()
    assert bid is not None
    return bid.id


def _upload_demo_pdf(client: TestClient, bid_id: str, headers: dict[str, str], filename: str = "gst_registration.pdf"):
    with open(_DEMO_PDF, "rb") as fh:
        return client.post(
            f"/api/v1/bids/{bid_id}/documents",
            headers=headers,
            files={"file": (filename, fh, "application/pdf")},
        )


def test_upload_classifies_and_extracts_fields(client: TestClient, auth_headers, bid_id: str) -> None:
    resp = _upload_demo_pdf(client, bid_id, auth_headers)
    assert resp.status_code == 201, resp.text

    body = resp.json()
    assert body["doc_type"] == "gst_registration"
    assert body["extraction_status"] == "complete"
    field_keys = {f["field_key"] for f in body["fields"]}
    assert "gstin" in field_keys


def test_uploaded_document_appears_in_the_bid_list(client: TestClient, auth_headers, bid_id: str) -> None:
    before = client.get(f"/api/v1/bids/{bid_id}/documents", headers=auth_headers).json()
    _upload_demo_pdf(client, bid_id, auth_headers)
    after = client.get(f"/api/v1/bids/{bid_id}/documents", headers=auth_headers).json()
    assert len(after) == len(before) + 1


def test_page_image_renders_a_png(client: TestClient, auth_headers, bid_id: str) -> None:
    doc_id = _upload_demo_pdf(client, bid_id, auth_headers).json()["id"]
    resp = client.get(f"/api/v1/documents/{doc_id}/pages/1/image", headers=auth_headers)
    assert resp.status_code == 200
    assert resp.headers["content-type"] == "image/png"
    assert len(resp.content) > 100


def test_reclassify_overrides_the_automatic_type(client: TestClient, auth_headers, bid_id: str) -> None:
    doc_id = _upload_demo_pdf(client, bid_id, auth_headers).json()["id"]
    resp = client.patch(
        f"/api/v1/documents/{doc_id}/reclassify",
        headers=auth_headers,
        json={"doc_type": "other"},
    )
    assert resp.status_code == 200
    body = resp.json()
    assert body["doc_type"] == "other"
    assert body["doc_type_set_by_officer"] is True
    assert body["doc_type_confidence"] == 1.0


def test_reclassify_rejects_an_unknown_doc_type(client: TestClient, auth_headers, bid_id: str) -> None:
    doc_id = _upload_demo_pdf(client, bid_id, auth_headers).json()["id"]
    resp = client.patch(
        f"/api/v1/documents/{doc_id}/reclassify",
        headers=auth_headers,
        json={"doc_type": "not_a_real_type"},
    )
    assert resp.status_code == 422


def test_delete_removes_the_document_and_is_idempotently_not_found(
    client: TestClient, auth_headers, bid_id: str
) -> None:
    doc_id = _upload_demo_pdf(client, bid_id, auth_headers).json()["id"]

    resp = client.delete(f"/api/v1/documents/{doc_id}", headers=auth_headers)
    assert resp.status_code == 204

    resp = client.get(f"/api/v1/documents/{doc_id}", headers=auth_headers)
    assert resp.status_code == 404

    resp = client.delete(f"/api/v1/documents/{doc_id}", headers=auth_headers)
    assert resp.status_code == 404


# -- Negative paths -----------------------------------------------------


def test_upload_requires_authentication(client: TestClient, bid_id: str) -> None:
    with open(_DEMO_PDF, "rb") as fh:
        resp = client.post(
            f"/api/v1/bids/{bid_id}/documents",
            files={"file": ("gst_registration.pdf", fh, "application/pdf")},
        )
    assert resp.status_code == 401


def test_viewer_cannot_upload(client: TestClient, viewer_token: str, bid_id: str) -> None:
    resp = _upload_demo_pdf(client, bid_id, {"Authorization": f"Bearer {viewer_token}"})
    assert resp.status_code == 403


def test_viewer_cannot_delete(client: TestClient, auth_headers, viewer_token: str, bid_id: str) -> None:
    doc_id = _upload_demo_pdf(client, bid_id, auth_headers).json()["id"]
    resp = client.delete(
        f"/api/v1/documents/{doc_id}", headers={"Authorization": f"Bearer {viewer_token}"}
    )
    assert resp.status_code == 403


def test_upload_rejects_a_disallowed_file_type(client: TestClient, auth_headers, bid_id: str) -> None:
    resp = client.post(
        f"/api/v1/bids/{bid_id}/documents",
        headers=auth_headers,
        files={"file": ("not_a_document.exe", b"MZ\x90\x00fake", "application/octet-stream")},
    )
    assert resp.status_code == 422


def test_upload_to_a_nonexistent_bid_is_not_found(client: TestClient, auth_headers) -> None:
    with open(_DEMO_PDF, "rb") as fh:
        resp = client.post(
            "/api/v1/bids/00000000-0000-0000-0000-000000000000/documents",
            headers=auth_headers,
            files={"file": ("gst_registration.pdf", fh, "application/pdf")},
        )
    assert resp.status_code == 404
