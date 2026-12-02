"""Sign-in, token handling and the role guards."""

from __future__ import annotations

from fastapi.testclient import TestClient

from app.core.deps import require_roles
from app.core.security import create_access_token, decode_access_token
from app.models.enums import UserRole

LOGIN = "/api/v1/auth/login"
ME = "/api/v1/auth/me"


def test_login_returns_token_and_user(client: TestClient) -> None:
    resp = client.post(LOGIN, json={"email": "officer@demo.codestrix.in", "password": "Demo@2026"})
    assert resp.status_code == 200

    body = resp.json()
    assert body["token_type"] == "bearer"
    assert body["user"]["role"] == "officer"
    assert body["user"]["email"] == "officer@demo.codestrix.in"
    assert body["expires_in_seconds"] > 0


def test_login_rejects_wrong_password(client: TestClient) -> None:
    resp = client.post(LOGIN, json={"email": "officer@demo.codestrix.in", "password": "wrong"})
    assert resp.status_code == 401
    # Must not reveal whether the account exists.
    assert resp.json()["detail"] == "Incorrect email or password."


def test_login_rejects_unknown_email_with_identical_message(client: TestClient) -> None:
    resp = client.post(LOGIN, json={"email": "nobody@demo.codestrix.in", "password": "Demo@2026"})
    assert resp.status_code == 401
    assert resp.json()["detail"] == "Incorrect email or password."


def test_me_requires_a_token(client: TestClient) -> None:
    assert client.get(ME).status_code == 401


def test_me_rejects_a_tampered_token(client: TestClient) -> None:
    resp = client.get(ME, headers={"Authorization": "Bearer not.a.real.token"})
    assert resp.status_code == 401


def test_me_returns_the_signed_in_user(client: TestClient, auth_headers: dict[str, str]) -> None:
    resp = client.get(ME, headers=auth_headers)
    assert resp.status_code == 200
    assert resp.json()["email"] == "officer@demo.codestrix.in"


def test_token_round_trip_carries_role() -> None:
    token = create_access_token(subject="abc-123", role="officer")
    claims = decode_access_token(token)
    assert claims is not None
    assert claims["sub"] == "abc-123"
    assert claims["role"] == "officer"
    assert claims["iss"] == "codestrix-bid-compliance"


def test_token_signed_with_another_key_is_rejected() -> None:
    from jose import jwt

    forged = jwt.encode({"sub": "1", "role": "admin"}, "some-other-key", algorithm="HS256")
    assert decode_access_token(forged) is None


def test_demo_credentials_are_listed_outside_production(client: TestClient) -> None:
    resp = client.get("/api/v1/auth/demo-credentials")
    assert resp.status_code == 200
    roles = {c["role"] for c in resp.json()}
    assert roles == {"officer", "admin", "viewer"}


def test_require_roles_builds_a_guard() -> None:
    """The guard is a callable dependency; construction alone must not raise."""
    guard = require_roles(UserRole.OFFICER, UserRole.ADMIN)
    assert callable(guard)


def test_login_is_recorded_in_the_audit_trail(client: TestClient, db) -> None:
    from sqlalchemy import select

    from app.models.audit import AuditEvent

    client.post(LOGIN, json={"email": "admin@demo.codestrix.in", "password": "Demo@2026"})

    events = db.scalars(
        select(AuditEvent).where(
            AuditEvent.action == "login", AuditEvent.actor_email == "admin@demo.codestrix.in"
        )
    ).all()
    assert len(events) >= 1
    assert events[0].actor_role == "admin"
