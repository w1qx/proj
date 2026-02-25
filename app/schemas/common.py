"""Common / shared Pydantic schemas."""

from __future__ import annotations

from typing import Any, Generic, TypeVar

from pydantic import BaseModel, Field

T = TypeVar("T")


class PaginatedResponse(BaseModel, Generic[T]):
    items: list[T] = Field(default_factory=list)
    total: int = 0
    page: int = 1
    page_size: int = 50
    pages: int = 0


class HealthResponse(BaseModel):
    status: str = "ok"
    version: str = "1.0.0"


class ReadinessResponse(BaseModel):
    status: str = "ok"
    database: str = "ok"
    redis: str = "ok"


class StatsResponse(BaseModel):
    period: str  # daily / weekly / monthly
    total_telemetry: int = 0
    total_alerts: int = 0
    alerts_by_severity: dict[str, int] = Field(default_factory=dict)
    alerts_by_rule: dict[str, int] = Field(default_factory=dict)
    active_drones: int = 0
    active_missions: int = 0
    avg_battery: float | None = None
    top_detection_types: list[dict[str, Any]] = Field(default_factory=list)


class MessageResponse(BaseModel):
    message: str
    detail: str | None = None
