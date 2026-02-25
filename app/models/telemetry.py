"""Telemetry + Detection models — raw drone data."""

from __future__ import annotations

import uuid
from datetime import datetime

from sqlalchemy import DateTime, Float, ForeignKey, Integer, String
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base


class TelemetryLog(Base):
    __tablename__ = "telemetry_logs"

    drone_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("drones.id"), nullable=False, index=True
    )
    mission_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("missions.id"), nullable=True, index=True
    )
    timestamp: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, index=True
    )

    # GPS
    lat: Mapped[float] = mapped_column(Float, nullable=False)
    lon: Mapped[float] = mapped_column(Float, nullable=False)
    alt: Mapped[float] = mapped_column(Float, nullable=False)
    hdop: Mapped[float | None] = mapped_column(Float, nullable=True)

    # Operational
    battery_level: Mapped[float] = mapped_column(Float, nullable=False)
    velocity: Mapped[float | None] = mapped_column(Float, nullable=True)
    heading: Mapped[float | None] = mapped_column(Float, nullable=True)
    camera_frame_id: Mapped[str | None] = mapped_column(String(255), nullable=True)

    # Relationships
    detections: Mapped[list["Detection"]] = relationship(
        "Detection", back_populates="telemetry", cascade="all, delete-orphan", lazy="selectin"
    )


class Detection(Base):
    __tablename__ = "detections"

    telemetry_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("telemetry_logs.id"), nullable=False, index=True
    )
    type: Mapped[str] = mapped_column(String(100), nullable=False, index=True)
    confidence: Mapped[float] = mapped_column(Float, nullable=False)
    bbox: Mapped[dict | None] = mapped_column(JSONB, nullable=True)
    bbox_rel: Mapped[dict | None] = mapped_column(JSONB, nullable=True)
    size: Mapped[int | None] = mapped_column(Integer, nullable=True)
    extra_meta: Mapped[dict | None] = mapped_column(JSONB, nullable=True)

    # Relationships
    telemetry: Mapped["TelemetryLog"] = relationship("TelemetryLog", back_populates="detections")
