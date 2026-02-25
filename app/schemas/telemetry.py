"""Pydantic schemas for telemetry ingestion."""

from __future__ import annotations

import uuid
from datetime import datetime

from pydantic import BaseModel, Field, field_validator


class GPSData(BaseModel):
    lat: float = Field(..., ge=-90, le=90, description="Latitude")
    lon: float = Field(..., ge=-180, le=180, description="Longitude")
    alt: float = Field(..., description="Altitude in meters")
    hdop: float | None = Field(None, ge=0, description="Horizontal dilution of precision")


class DetectionItem(BaseModel):
    id: str | None = Field(None, description="Optional detection ID")
    type: str = Field(..., min_length=1, max_length=100, description="Detection type")
    confidence: float = Field(..., ge=0.0, le=1.0, description="Confidence score 0-1")
    bbox: dict | None = Field(None, description="Absolute bounding box {x, y, w, h}")
    bbox_rel: dict | None = Field(None, description="Relative bounding box {x, y, w, h} (0-1)")
    size: int | None = Field(None, ge=0, description="Object size in pixels")
    extra_meta: dict | None = Field(None, description="Additional metadata")


class TelemetryIngest(BaseModel):
    drone_id: uuid.UUID = Field(..., description="Drone identifier")
    timestamp: datetime = Field(..., description="ISO8601 timestamp")
    mission_id: uuid.UUID | None = Field(None, description="Active mission ID")
    gps: GPSData
    battery_level: float = Field(..., ge=0, le=100, description="Battery percentage 0-100")
    velocity: float | None = Field(None, ge=0, description="Speed m/s")
    heading: float | None = Field(None, ge=0, lt=360, description="Heading in degrees")
    detections: list[DetectionItem] = Field(default_factory=list)
    camera_frame_id: str | None = Field(None, max_length=255)

    @field_validator("detections")
    @classmethod
    def limit_detections(cls, v: list[DetectionItem]) -> list[DetectionItem]:
        if len(v) > 200:
            raise ValueError("Maximum 200 detections per payload")
        return v


class TelemetryResponse(BaseModel):
    id: uuid.UUID
    drone_id: uuid.UUID
    timestamp: datetime
    lat: float
    lon: float
    alt: float
    battery_level: float
    detection_count: int
    created_at: datetime

    model_config = {"from_attributes": True}


class TelemetryBatchIngest(BaseModel):
    """For batched offline-cache uploads."""
    items: list[TelemetryIngest] = Field(..., max_length=100)
