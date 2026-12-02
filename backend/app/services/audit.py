"""
The single way to write an audit event.

Every state-changing operation calls record_event(). Because the audit trail is
append-only, this module offers no update or delete.
"""

from __future__ import annotations

import json
from typing import Any

from sqlalchemy.orm import Session

from app.db.base import utcnow
from app.models.audit import AuditEvent
from app.models.enums import AuditAction
from app.models.user import User


def _as_text(value: Any) -> str | None:
    if value is None:
        return None
    if isinstance(value, str):
        return value
    return json.dumps(value, default=str, ensure_ascii=False)


def record_event(
    db: Session,
    *,
    action: AuditAction,
    actor: User | None = None,
    entity_type: str | None = None,
    entity_id: str | None = None,
    bid_id: str | None = None,
    summary: str | None = None,
    previous_value: Any = None,
    new_value: Any = None,
    rule_pack_version: str | None = None,
    model_version: str | None = None,
    ip_address: str | None = None,
    user_agent: str | None = None,
    commit: bool = True,
) -> AuditEvent:
    """Append one immutable audit row. Returns the created event."""
    event = AuditEvent(
        occurred_at=utcnow(),
        actor_id=actor.id if actor else None,
        actor_email=actor.email if actor else None,
        actor_role=actor.role if actor else None,
        action=action.value,
        entity_type=entity_type,
        entity_id=entity_id,
        bid_id=bid_id,
        summary=summary,
        previous_value=_as_text(previous_value),
        new_value=_as_text(new_value),
        rule_pack_version=rule_pack_version,
        model_version=model_version,
        ip_address=ip_address,
        user_agent=user_agent,
    )
    db.add(event)
    if commit:
        db.commit()
        db.refresh(event)
    return event
