"""The probes an orchestrator hits, and the data-provenance notice."""

from __future__ import annotations

from fastapi.testclient import TestClient


def test_health_is_open_and_reports_portal_mode(client: TestClient) -> None:
    resp = client.get("/health")
    assert resp.status_code == 200

    body = resp.json()
    assert body["status"] == "ok"
    assert body["portal_mode"] == "mock"
    # The simulated-data disclaimer must be present whenever mock mode is on.
    assert "SIMULATED" in body["portal_data_notice"]
    assert "GSTN" in body["portal_data_notice"]


def test_ready_reports_database(client: TestClient) -> None:
    resp = client.get("/ready")
    assert resp.status_code == 200

    body = resp.json()
    assert body["ready"] is True

    checks = {c["name"]: c for c in body["checks"]}
    assert checks["database"]["ok"] is True
    # Redis is optional: it must be reported but must never block readiness.
    assert "redis" in checks


def test_openapi_schema_is_served(client: TestClient) -> None:
    resp = client.get("/openapi.json")
    assert resp.status_code == 200
    assert "/api/v1/auth/login" in resp.json()["paths"]
