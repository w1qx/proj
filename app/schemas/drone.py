"""Pydantic schemas for drones."""

from __future__ import annotations

import uuid
from datetime import datetime

from pydantic import BaseModel, Field


class DroneRegister(BaseModel):
    name: str = Field(..., min_length=1, max_length=200)
    serial_number: str = Field(..., min_length=1, max_length=100)
    facility_id: str | None = Field(None, max_length=100)
    region: str | None = Field(None, max_length=100)
    model: str | None = Field(None, max_length=200)


class DroneResponse(BaseModel):
    id: uuid.UUID
    name: str
    serial_number: str
    facility_id: str | None = None
    region: str | None = None
    status: str
    model: str | None = None
    created_at: datetime

    model_config = {"from_attributes": True}
