"""Request/response bodies for tender authoring: create a draft tender from
an uploaded NIT, review/edit the AI-proposed requirement set, and lock it."""

from __future__ import annotations

import json
from datetime import date, datetime

from pydantic import BaseModel, Field, field_validator


class TenderRequirementOut(BaseModel):
    id: str
    rule_key: str
    category: str
    label: str
    description: str | None = None
    is_mandatory: bool
    weight: float
    parameters: dict = {}
    source_page: int | None = None
    source_quote: str | None = None
    extraction_confidence: float | None = None
    edited_by_officer: bool
    sort_order: int

    model_config = {"from_attributes": True}

    @field_validator("parameters", mode="before")
    @classmethod
    def _parse_parameters(cls, v):
        if isinstance(v, str):
            try:
                return json.loads(v)
            except ValueError:
                return {}
        return v or {}


class TenderOut(BaseModel):
    id: str
    reference_no: str
    title: str
    organisation: str
    category: str | None = None
    description: str | None = None
    estimated_value_inr: float | None = None
    emd_amount_inr: float | None = None
    local_content_threshold_pct: float | None = None
    msme_reserved: bool
    published_on: date | None = None
    bid_due_on: date | None = None
    is_locked: bool
    locked_at: datetime | None = None
    created_at: datetime
    requirements: list[TenderRequirementOut] = []

    model_config = {"from_attributes": True}


class TenderListItem(BaseModel):
    id: str
    reference_no: str
    title: str
    category: str | None = None
    is_locked: bool
    requirement_count: int
    created_at: datetime

    model_config = {"from_attributes": True}


class TenderExtractMeta(BaseModel):
    """Form fields submitted alongside the NIT file upload."""

    reference_no: str = Field(min_length=1, max_length=120)
    title: str = Field(min_length=1, max_length=500)
    category: str | None = None
    estimated_value_inr: float | None = None
    emd_amount_inr: float | None = None
    local_content_threshold_pct: float | None = None
    msme_reserved: bool = False
    published_on: date | None = None
    bid_due_on: date | None = None


class TenderExtractResponse(BaseModel):
    tender: TenderOut
    generation_mode: str  # "llm" | "heuristic" | "llm_failed_fallback_heuristic"


class TenderRequirementUpdate(BaseModel):
    label: str | None = Field(default=None, min_length=1, max_length=500)
    description: str | None = None
    category: str | None = None
    is_mandatory: bool | None = None
    weight: float | None = None
    parameters: dict | None = None


class TenderRequirementCreate(BaseModel):
    rule_key: str = Field(min_length=1, max_length=120)
    category: str
    label: str = Field(min_length=1, max_length=500)
    description: str | None = None
    is_mandatory: bool = True
    weight: float = 2.0
    parameters: dict = {}
