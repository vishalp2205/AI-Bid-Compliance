"""Portal adapters and the verification service.

Adapters are exercised via `_mock_verify` directly, bypassing the simulated
latency/timeout in `BaseMockAdapter.verify` so these stay fast and
deterministic. `run_verifications` is exercised end to end below with the
simulated failure rate forced to zero for the same reason.
"""

from __future__ import annotations

from types import SimpleNamespace

import pytest

from app.models.enums import PortalSource, PortalStatus
from app.services.portals.adapters import (
    ADAPTERS,
    BisAdapter,
    DebarmentAdapter,
    DigiLockerAdapter,
    GstnAdapter,
    MakeInIndiaAdapter,
    NsicAdapter,
    UdyamAdapter,
)


def _bidder(**kwargs) -> SimpleNamespace:
    defaults = {
        "legal_name": "Some New Bidder Pvt Ltd",
        "pan": None,
        "gstin": None,
        "udyam_number": None,
        "cin": None,
        "nsic_reg_no": None,
    }
    defaults.update(kwargs)
    return SimpleNamespace(**defaults)


def test_udyam_not_applicable_when_number_is_absent() -> None:
    result = UdyamAdapter()._mock_verify({"bidder": _bidder(udyam_number=None)})
    assert result.status == PortalStatus.NOT_APPLICABLE


def test_udyam_not_verified_for_a_malformed_number() -> None:
    result = UdyamAdapter()._mock_verify({"bidder": _bidder(udyam_number="not-a-real-number")})
    assert result.status == PortalStatus.NOT_VERIFIED


def test_udyam_mismatch_for_the_known_mismatch_archetype() -> None:
    """Thamirabarani Valves is the seeded mismatch archetype in fixtures.py."""
    bidder = _bidder(
        legal_name="Thamirabarani Valves Private Limited",
        udyam_number="UDYAM-TN-01-1234567",
    )
    result = UdyamAdapter()._mock_verify({"bidder": bidder})
    assert result.status == PortalStatus.MISMATCH
    assert "Valves & Controls" in (result.registered_name or "")


def test_debarment_flags_the_known_debarred_bidder() -> None:
    """Coromandel Heavy Fabrication is the seeded debarred archetype."""
    bidder = _bidder(legal_name="Coromandel Heavy Fabrication Private Limited")
    result = DebarmentAdapter()._mock_verify({"bidder": bidder})
    assert result.status == PortalStatus.MISMATCH
    assert "debarment" in result.message.lower()


def test_debarment_clean_for_an_unlisted_bidder() -> None:
    result = DebarmentAdapter()._mock_verify({"bidder": _bidder()})
    assert result.status != PortalStatus.MISMATCH


def test_gstn_expired_for_the_known_expired_archetype() -> None:
    """Sethu Techno Traders is the seeded GST-expired archetype."""
    bidder = _bidder(legal_name="Sethu Techno Traders", gstin="33AAFCK1234M1ZN")
    result = GstnAdapter()._mock_verify({"bidder": bidder})
    assert result.status == PortalStatus.EXPIRED


def test_bis_missing_for_the_known_bis_missing_archetype() -> None:
    bidder = _bidder(legal_name="Sethu Techno Traders")
    result = BisAdapter()._mock_verify({"bidder": bidder})
    assert result.status == PortalStatus.MISSING


def test_nsic_not_applicable_when_registration_number_is_absent() -> None:
    result = NsicAdapter()._mock_verify({"bidder": _bidder(nsic_reg_no=None)})
    assert result.status == PortalStatus.NOT_APPLICABLE


def test_make_in_india_is_always_not_applicable() -> None:
    """No real portal exists for this check -- see adapters.py."""
    result = MakeInIndiaAdapter()._mock_verify({"bidder": _bidder()})
    assert result.status == PortalStatus.NOT_APPLICABLE


def test_digilocker_always_needs_review() -> None:
    result = DigiLockerAdapter()._mock_verify({"bidder": _bidder()})
    assert result.status == PortalStatus.NEEDS_REVIEW


def test_all_twelve_adapters_are_registered() -> None:
    assert len(ADAPTERS) == 12
    assert set(ADAPTERS.keys()) == set(PortalSource)


@pytest.mark.parametrize("source,adapter", list(ADAPTERS.items()))
def test_every_adapter_reports_its_own_source(source, adapter) -> None:
    assert adapter.source == source


def test_run_verifications_persists_one_row_per_source(db, monkeypatch: pytest.MonkeyPatch) -> None:
    from sqlalchemy import select

    from app.core.config import settings
    from app.models.bid import Bid
    from app.models.user import User
    from app.services.portals.service import run_verifications

    # Deterministic: the base adapter simulates an occasional portal
    # timeout, which would make this test flaky at the default rate.
    monkeypatch.setattr(settings, "PORTAL_MOCK_FAILURE_RATE", 0.0)

    bid = db.scalars(select(Bid)).first()
    officer = db.scalars(select(User).where(User.role == "officer")).first()
    assert bid is not None and officer is not None

    rows = run_verifications(db, bid, officer)
    db.commit()

    assert len(rows) == len(PortalSource)
    assert {r.source for r in rows} == {s.value for s in PortalSource}


def test_run_verifications_is_idempotent_per_bid(db, monkeypatch: pytest.MonkeyPatch) -> None:
    from sqlalchemy import select

    from app.core.config import settings
    from app.models.bid import Bid
    from app.models.user import User
    from app.models.verification import PortalVerification
    from app.services.portals.service import run_verifications

    monkeypatch.setattr(settings, "PORTAL_MOCK_FAILURE_RATE", 0.0)

    bid = db.scalars(select(Bid)).first()
    officer = db.scalars(select(User).where(User.role == "officer")).first()

    run_verifications(db, bid, officer)
    db.commit()
    run_verifications(db, bid, officer)
    db.commit()

    rows = db.scalars(select(PortalVerification).where(PortalVerification.bid_id == bid.id)).all()
    # Re-running must update the existing 12 rows, not append new ones.
    assert len(rows) == len(PortalSource)


def test_is_stale_treats_naive_expiry_as_utc() -> None:
    """SQLite round-trips a tz-aware datetime as naive; is_stale must not
    raise or misbehave when comparing it against the current time."""
    from datetime import datetime, timedelta

    from app.models.verification import PortalVerification

    row = PortalVerification(source="udyam", status="verified")
    row.expires_at = datetime.utcnow() - timedelta(hours=1)  # naive, already past
    assert row.is_stale is True

    row.expires_at = datetime.utcnow() + timedelta(hours=1)  # naive, still fresh
    assert row.is_stale is False


def test_is_stale_is_false_with_no_expiry() -> None:
    from app.models.verification import PortalVerification

    row = PortalVerification(source="udyam", status="verified")
    row.expires_at = None
    assert row.is_stale is False
