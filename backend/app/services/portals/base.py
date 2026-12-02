"""
The Portal Adapter Layer's interface.

One class per government source, all conforming to this Protocol. The
brief's constraint is absolute: no code here scrapes, logs into, or
automates a real government portal -- doing so needs a formal API agreement
this team does not have, and would breach the portals' terms. Instead every
adapter runs in one of three modes:

  mock    (default) -- reads from the synthetic fixtures in fixtures.py
  sandbox -- calls PORTAL_SANDBOX_BASE_URL, if one is ever provisioned
  live    -- disabled; raises PortalNotConfigured rather than pretending

Swapping mock for sandbox or live is a configuration change, not a rewrite --
that is the point of the interface existing at all.
"""

from __future__ import annotations

import random
import time
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from typing import Protocol

from app.core.config import settings
from app.core.logging import get_logger
from app.models.enums import DataSourceMode, PortalSource, PortalStatus

log = get_logger(__name__)


class PortalNotConfigured(Exception):
    """Raised by every adapter in 'live' mode. Phase 1-3 never provisions live access."""


@dataclass
class VerificationResult:
    source: PortalSource
    status: PortalStatus
    data_source_mode: DataSourceMode
    lookup_key: str | None = None
    registered_name: str | None = None
    registered_address: str | None = None
    valid_from: str | None = None   # ISO date, kept as str -- this crosses a JSON boundary
    valid_to: str | None = None
    message: str = ""
    latency_ms: int = 0
    raw_response: dict = field(default_factory=dict)


class PortalAdapter(Protocol):
    source: PortalSource

    def verify(self, payload: dict) -> VerificationResult: ...


class BaseMockAdapter:
    """
    Shared plumbing for every mock-mode adapter: simulated latency, a
    simulated occasional timeout (so the UI's failure states are actually
    exercised in the demo, not just its happy path), and the SIMULATED
    data-source stamp every response must carry.
    """

    source: PortalSource

    def verify(self, payload: dict) -> VerificationResult:
        latency_s = random.uniform(
            settings.PORTAL_MOCK_MIN_LATENCY_MS / 1000, settings.PORTAL_MOCK_MAX_LATENCY_MS / 1000
        )
        time.sleep(min(latency_s, 0.05))  # capped in-process; real latency is simulated in the number reported
        latency_ms = int(latency_s * 1000)

        if random.random() < settings.PORTAL_MOCK_FAILURE_RATE:
            log.info("portal_mock_timeout", extra={"source": self.source.value})
            return VerificationResult(
                source=self.source,
                status=PortalStatus.PORTAL_UNAVAILABLE,
                data_source_mode=DataSourceMode.SIMULATED,
                message="The simulated portal did not respond in time. Retry the verification.",
                latency_ms=latency_ms,
            )

        result = self._mock_verify(payload)
        result.latency_ms = latency_ms
        result.data_source_mode = DataSourceMode.SIMULATED
        return result

    def _mock_verify(self, payload: dict) -> VerificationResult:
        raise NotImplementedError


def dispatch(adapter: PortalAdapter, payload: dict) -> VerificationResult:
    """Route to the configured mode. Every adapter is built for mock mode;
    this is where sandbox/live would be wired in without touching the
    adapters themselves."""
    if settings.PORTAL_MODE == "mock":
        return adapter.verify(payload)

    if settings.PORTAL_MODE == "sandbox":
        if not settings.PORTAL_SANDBOX_BASE_URL:
            raise PortalNotConfigured(
                "PORTAL_MODE is 'sandbox' but PORTAL_SANDBOX_BASE_URL is not set."
            )
        raise PortalNotConfigured(
            "Sandbox integration is not implemented in this prototype -- "
            "no official sandbox credentials have been provisioned."
        )

    raise PortalNotConfigured(
        f"PORTAL_MODE is 'live', which this deployment does not support. "
        f"Live access to {adapter.source.value} requires an API agreement "
        f"arranged through CPCL/NIC."
    )


def ttl_expiry() -> datetime:
    return datetime.now(timezone.utc) + timedelta(hours=settings.PORTAL_CACHE_TTL_HOURS)
