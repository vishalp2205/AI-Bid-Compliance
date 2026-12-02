"""Request/response bodies for the portal adapter layer."""

from __future__ import annotations

from datetime import date, datetime

from pydantic import BaseModel


class PortalVerificationOut(BaseModel):
    id: str
    source: str
    lookup_key: str | None
    status: str
    data_source_mode: str
    registered_name: str | None
    registered_address: str | None
    valid_from: date | None
    valid_to: date | None
    message: str | None
    latency_ms: int | None
    fetched_at: datetime | None
    expires_at: datetime | None
    is_stale: bool

    model_config = {"from_attributes": True}


class RunVerificationRequest(BaseModel):
    sources: list[str] | None = None  # null = run all twelve
