"""Pydantic schemas for alerts."""

from __future__ import annotations

import uuid
from datetime import datetime

from pydantic import BaseModel, Field


class AlertResponse(BaseModel):
    id: uuid.UUID
    drone_id: uuid.UUID
    mission_id: uuid.UUID | None = None
    severity: str
    rule_type: str
    title: str
    description: str | None = None
    evidence: dict | None = None
    acknowledged: bool = False
    acknowledged_by: uuid.UUID | None = None
    acknowledged_at: datetime | None = None
    created_at: datetime

    model_config = {"from_attributes": True}


class AlertAcknowledge(BaseModel):
    notes: str | None = Field(None, max_length=1000)


class AlertListParams(BaseModel):
    severity: str | None = None
    drone_id: uuid.UUID | None = None
    mission_id: uuid.UUID | None = None
    rule_type: str | None = None
    acknowledged: bool | None = None
    date_from: datetime | None = None
    date_to: datetime | None = None
    page: int = Field(1, ge=1)
    page_size: int = Field(50, ge=1, le=200)


class AlertWebSocketPayload(BaseModel):
    """Minimal payload pushed over WebSocket."""
    alert_id: str
    severity: str
    rule_type: str
    title: str
    drone_id: str
    timestamp: str
    report_url: str | None = None
    image_url: str | None = None
