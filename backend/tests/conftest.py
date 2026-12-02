"""
Shared pytest fixtures.

Every test runs against a fresh SQLite file in the OS temp directory, seeded
with the demo data. That keeps tests fast and completely isolated from the
developer's real database.
"""

from __future__ import annotations

import contextlib
import os
import tempfile
from collections.abc import Generator
from pathlib import Path

import pytest

# These must be set BEFORE app modules are imported, because settings are read
# once at import time.
_TMP_DB = Path(tempfile.gettempdir()) / "codestrix_test.db"
os.environ["DATABASE_URL"] = f"sqlite:///{_TMP_DB}"
os.environ["ENVIRONMENT"] = "test"
os.environ["SECRET_KEY"] = "test-secret-key-not-used-anywhere-real"
os.environ["PORTAL_MODE"] = "mock"
# Tests that assert "falls back to template without a configured LLM" need
# that to actually be true regardless of what the developer's own .env
# says -- a laptop with Ollama running locally for real use (see
# services/llm/client.py) would otherwise make those tests flaky depending
# on whether Ollama happens to be running when `pytest` is invoked. Same
# isolation principle as DATABASE_URL/PORTAL_MODE above, just for the LLM.
os.environ["LLM_PROVIDER"] = "none"

from fastapi.testclient import TestClient  # noqa: E402
from sqlalchemy.orm import Session  # noqa: E402

from app.db.session import SessionLocal, engine  # noqa: E402
from app.main import app  # noqa: E402
from app.models import Base  # noqa: E402
from seeds.run_seed import seed_bidders, seed_bids, seed_tenders, seed_users  # noqa: E402


@pytest.fixture(scope="session", autouse=True)
def _database() -> Generator[None, None, None]:
    """Build the schema once per test session and seed it."""
    if _TMP_DB.exists():
        _TMP_DB.unlink(missing_ok=True)

    Base.metadata.create_all(engine)
    with SessionLocal() as db:
        seed_users(db)
        seed_tenders(db)
        seed_bidders(db)
        seed_bids(db)

    yield

    Base.metadata.drop_all(engine)

    # SQLAlchemy's SQLite driver keeps pooled connections open until the
    # engine is disposed. On POSIX that doesn't stop the file from being
    # unlinked (the inode just stays alive until the last handle closes),
    # but Windows holds an OS-level lock on an open file -- deleting it
    # under an active connection raises WinError 32. Disposing first closes
    # every pooled connection so the delete succeeds on both platforms.
    engine.dispose()
    # Best-effort cleanup only: a leftover temp file from a run that still
    # has a handle open elsewhere must not fail the whole suite.
    with contextlib.suppress(OSError):
        _TMP_DB.unlink(missing_ok=True)


@pytest.fixture
def db() -> Generator[Session, None, None]:
    session = SessionLocal()
    try:
        yield session
    finally:
        session.close()


@pytest.fixture
def client() -> Generator[TestClient, None, None]:
    with TestClient(app) as c:
        yield c


@pytest.fixture
def officer_token(client: TestClient) -> str:
    resp = client.post(
        "/api/v1/auth/login",
        json={"email": "officer@demo.codestrix.in", "password": "Demo@2026"},
    )
    assert resp.status_code == 200, resp.text
    return resp.json()["access_token"]


@pytest.fixture
def viewer_token(client: TestClient) -> str:
    resp = client.post(
        "/api/v1/auth/login",
        json={"email": "viewer@demo.codestrix.in", "password": "Demo@2026"},
    )
    assert resp.status_code == 200, resp.text
    return resp.json()["access_token"]


@pytest.fixture
def auth_headers(officer_token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {officer_token}"}
