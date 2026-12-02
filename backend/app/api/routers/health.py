"""
Liveness and readiness.

/health  -- "the process is up". Never touches the database, so a container
            orchestrator can use it without generating load.
/ready   -- "the process can serve traffic": checks the database, and reports
            Redis and the portal mode. Degraded dependencies are reported, not
            hidden, but Redis being down does NOT make the app unready because
            the job queue falls back to running synchronously.
"""

from __future__ import annotations

import time

from fastapi import APIRouter, Depends, Response, status
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.core.config import settings
from app.db.base import utcnow
from app.db.session import get_db
from app.schemas.common import HealthResponse, ReadinessCheck, ReadinessResponse

router = APIRouter(tags=["system"])

APP_VERSION = "0.1.0-phase1"

PORTAL_NOTICE = (
    "Government portal responses in this deployment are SIMULATED. "
    "No live connection is made to GeM, GSTN, Udyam, Income Tax, MCA21, EPFO, "
    "ESIC, DigiLocker, BIS, Startup India or NSIC. Production use requires "
    "official API access arranged through the procuring organisation."
)


@router.get("/health", response_model=HealthResponse, summary="Liveness probe")
def health() -> HealthResponse:
    return HealthResponse(
        status="ok",
        app=settings.APP_NAME,
        environment=settings.ENVIRONMENT,
        version=APP_VERSION,
        portal_mode=settings.PORTAL_MODE,
        portal_data_notice=PORTAL_NOTICE if settings.PORTAL_MODE == "mock" else "",
        server_time=utcnow(),
    )


@router.get("/ready", response_model=ReadinessResponse, summary="Readiness probe")
def ready(response: Response, db: Session = Depends(get_db)) -> ReadinessResponse:
    checks: list[ReadinessCheck] = []

    # --- database (required) ----------------------------------------------
    started = time.perf_counter()
    try:
        db.execute(text("SELECT 1"))
        checks.append(
            ReadinessCheck(
                name="database",
                ok=True,
                detail="postgres" if not settings.is_sqlite else "sqlite",
                latency_ms=round((time.perf_counter() - started) * 1000, 2),
            )
        )
    except Exception as exc:  # noqa: BLE001 - surface the real reason to the operator
        checks.append(ReadinessCheck(name="database", ok=False, detail=str(exc)[:300]))

    # --- redis (optional) --------------------------------------------------
    redis_ok, redis_detail = _check_redis()
    checks.append(
        ReadinessCheck(
            name="redis",
            ok=True,  # optional: never blocks readiness
            detail=redis_detail if redis_ok else f"unavailable - jobs run synchronously ({redis_detail})",
        )
    )

    # --- portal mode (informational) --------------------------------------
    checks.append(
        ReadinessCheck(name="portal_mode", ok=True, detail=settings.PORTAL_MODE)
    )

    ready_flag = all(c.ok for c in checks)
    if not ready_flag:
        response.status_code = status.HTTP_503_SERVICE_UNAVAILABLE

    return ReadinessResponse(ready=ready_flag, checks=checks)


def _check_redis() -> tuple[bool, str]:
    """Ping Redis without making it a hard dependency of the API."""
    try:
        import redis  # imported lazily so the app runs without the package

        client = redis.Redis.from_url(settings.REDIS_URL, socket_connect_timeout=1)
        client.ping()
        return True, "connected"
    except Exception as exc:  # noqa: BLE001
        return False, type(exc).__name__
