"""
FastAPI application factory.

Run locally with:   uvicorn app.main:app --reload --port 8000
Interactive docs at http://localhost:8000/docs
"""

from __future__ import annotations

import time
import uuid

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.api.router import api_router
from app.api.routers import health as health_router
from app.core.config import settings
from app.core.logging import configure_logging, get_logger

configure_logging("DEBUG" if settings.DEBUG else "INFO")
log = get_logger(__name__)

DESCRIPTION = """
Decision-support platform for verifying bidder eligibility and statutory
compliance in public procurement.

**The system does not qualify or disqualify anyone.** It produces an
evidence-backed *recommendation*; the final decision is recorded by the
Procurement Officer and written to an immutable audit trail.

**Data notice:** government portal responses in this deployment are simulated.
No live connection is made to any government system.
"""


def create_app() -> FastAPI:
    app = FastAPI(
        title=settings.APP_NAME,
        description=DESCRIPTION,
        version="0.1.0-phase1",
        docs_url="/docs",
        redoc_url="/redoc",
        openapi_url="/openapi.json",
    )

    # --- CORS -------------------------------------------------------------
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.BACKEND_CORS_ORIGINS,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    # --- request id + access log -----------------------------------------
    @app.middleware("http")
    async def add_request_context(request: Request, call_next):
        request_id = request.headers.get("x-request-id") or str(uuid.uuid4())
        started = time.perf_counter()

        response = await call_next(request)

        duration_ms = round((time.perf_counter() - started) * 1000, 2)
        response.headers["x-request-id"] = request_id
        log.info(
            "http_request",
            extra={
                "request_id": request_id,
                "method": request.method,
                "path": request.url.path,
                "status_code": response.status_code,
                "duration_ms": duration_ms,
            },
        )
        return response

    # --- unhandled errors never leak a stack trace to the client ----------
    @app.exception_handler(Exception)
    async def unhandled_exception_handler(request: Request, exc: Exception):
        log.exception("unhandled_error", extra={"path": request.url.path})
        return JSONResponse(
            status_code=500,
            content={"detail": "An unexpected error occurred. The incident has been logged."},
        )

    # --- routes -----------------------------------------------------------
    app.include_router(health_router.router)                       # /health, /ready
    app.include_router(api_router, prefix=settings.API_V1_PREFIX)  # /api/v1/...

    @app.get("/", include_in_schema=False)
    def root():
        return {
            "name": settings.APP_NAME,
            "docs": "/docs",
            "health": "/health",
            "notice": "Prototype for Smart India Hackathon 2026. Not an official Government of India system.",
        }

    # Make sure the upload directory exists before the first request.
    settings.storage_path.mkdir(parents=True, exist_ok=True)

    log.info(
        "app_started",
        extra={
            "environment": settings.ENVIRONMENT,
            "portal_mode": settings.PORTAL_MODE,
            "database": "sqlite" if settings.is_sqlite else "postgres",
        },
    )
    return app


app = create_app()
