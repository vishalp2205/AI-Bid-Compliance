"""Aggregates every versioned router behind a single object main.py can mount."""

from __future__ import annotations

from fastapi import APIRouter

from app.api.routers import (
    audit,
    auth,
    bids,
    clarifications,
    compliance,
    dashboard,
    decisions,
    documents,
    portals,
    reports,
    tenders,
)

api_router = APIRouter()
api_router.include_router(auth.router)
api_router.include_router(bids.router)
api_router.include_router(documents.router)
api_router.include_router(portals.router)
api_router.include_router(compliance.router)
api_router.include_router(decisions.router)
api_router.include_router(clarifications.router)
api_router.include_router(audit.router)
api_router.include_router(reports.router)
api_router.include_router(dashboard.router)
api_router.include_router(tenders.router)

# Phase 4 adds: decisions + rule overrides, clarifications, audit trail, PDF reports,
# and the real dashboard summary (replacing the Phase-1 "Available in Phase 4" tiles).
# tenders.router (NIT upload -> AI-extracted requirement set -> edit -> lock) was
# already built on this machine but never registered here -- wired in now.
