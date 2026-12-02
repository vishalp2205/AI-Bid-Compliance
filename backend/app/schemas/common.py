"""Shared response envelopes and small value objects."""

from __future__ import annotations

from datetime import datetime
from typing import Generic, TypeVar

from pydantic import BaseModel, Field

T = TypeVar("T")


class Message(BaseModel):
    detail: str


class Page(BaseModel, Generic[T]):
    """Simple offset pagination envelope used by every list endpoint."""

    items: list[T]
    total: int
    limit: int
    offset: int


class HealthResponse(BaseModel):
    status: str = "ok"
    app: str
    environment: str
    version: str
    portal_mode: str
    portal_data_notice: str
    server_time: datetime


class ReadinessCheck(BaseModel):
    name: str
    ok: bool
    detail: str | None = None
    latency_ms: float | None = None


class ReadinessResponse(BaseModel):
    ready: bool
    checks: list[ReadinessCheck] = Field(default_factory=list)
