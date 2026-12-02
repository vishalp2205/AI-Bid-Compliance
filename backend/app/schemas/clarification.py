"""Request/response bodies for Phase 4 bidder clarification requests."""

from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel, field_validator


class ClarificationDraftIn(BaseModel):
    rule_result_id: str


class ClarificationEditIn(BaseModel):
    subject: str | None = None
    body: str | None = None


class ClarificationResponseIn(BaseModel):
    response_text: str

    @field_validator("response_text")
    @classmethod
    def _not_blank(cls, v: str) -> str:
        if not v or not v.strip():
            raise ValueError("response_text must not be blank.")
        return v.strip()


class ClarificationOut(BaseModel):
    id: str
    bid_id: str
    rule_result_id: str | None
    subject: str
    body: str
    status: str
    drafted_by_id: str | None
    sent_at: datetime | None
    due_by: datetime | None
    response_text: str | None
    responded_at: datetime | None
    created_at: datetime

    model_config = {"from_attributes": True}
