"""Pydantic schemas for missions."""

from __future__ import annotations

import uuid
from datetime import datetime

from pydantic import BaseModel, Field


class MissionStart(BaseModel):
    drone_id: uuid.UUID
    notes: str | None = Field(None, max_length=1000)
    area_geojson: str | None = Field(None, description="GeoJSON of planned area")


class MissionEnd(BaseModel):
    notes: str | None = Field(None, max_length=1000)
    area_geojson: str | None = Field(None, description="Actual scanned area GeoJSON")


class MissionResponse(BaseModel):
    id: uuid.UUID
    drone_id: uuid.UUID
    operator_id: uuid.UUID
    status: str
    started_at: datetime
    ended_at: datetime | None = None
    area_geojson: str | None = None
    notes: str | None = None
    created_at: datetime

    model_config = {"from_attributes": True}


class MissionReport(BaseModel):
    mission_id: uuid.UUID
    drone_id: uuid.UUID
    operator_id: uuid.UUID
    status: str
    started_at: datetime
    ended_at: datetime | None = None
    duration_seconds: float | None = None
    area_geojson: str | None = None
    total_detections: int = 0
    events_by_severity: dict[str, int] = Field(default_factory=dict)
    battery_start: float | None = None
    battery_end: float | None = None
    battery_usage: float | None = None
    key_frames: list[str] = Field(default_factory=list, description="Signed URLs")
    telemetry_count: int = 0
