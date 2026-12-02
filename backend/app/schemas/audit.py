"""Read-only view of the append-only audit trail."""

from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel


class AuditEventOut(BaseModel):
    id: str
    occurred_at: datetime
    actor_id: str | None
    actor_email: str | None
    actor_role: str | None
    action: str
    entity_type: str | None
    entity_id: str | None
    bid_id: str | None
    summary: str | None
    previous_value: str | None
    new_value: str | None
    rule_pack_version: str | None
    model_version: str | None

    model_config = {"from_attributes": True}
