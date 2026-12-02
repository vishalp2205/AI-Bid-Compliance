"""
Background tasks.

Phase 1 ships one real task -- a ping used to prove the worker is wired up --
plus the signatures the later phases will fill in. Keeping the stubs here
documents the intended pipeline without pretending it exists.
"""

from __future__ import annotations

from typing import Any

from app.core.logging import get_logger
from app.workers.celery_app import celery_app

log = get_logger(__name__)


@celery_app.task(name="system.ping")
def ping() -> dict[str, str]:
    """Round-trip check for the queue. Returned by the /ready diagnostics."""
    log.info("worker_ping")
    return {"status": "pong"}


@celery_app.task(name="pipeline.run_verification", bind=True)
def run_verification(self, bid_id: str) -> dict[str, Any]:  # noqa: ARG001
    """
    Drive one bid through extraction -> portal verification -> rules -> scoring.

    Implemented across Phase 2 and Phase 3. Raising here rather than returning
    a fake success is deliberate: a stub that silently "succeeds" is how a demo
    ends up showing numbers nothing produced.
    """
    raise NotImplementedError(
        "The verification pipeline is implemented in Phase 2 (extraction, portals) "
        "and Phase 3 (rules, scoring)."
    )
