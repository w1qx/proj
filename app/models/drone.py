"""Drone registry model."""

from __future__ import annotations

import enum

from sqlalchemy import Enum, String
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base


class DroneStatus(str, enum.Enum):
    active = "active"
    inactive = "inactive"
    maintenance = "maintenance"


class Drone(Base):
    __tablename__ = "drones"

    name: Mapped[str] = mapped_column(String(200), nullable=False)
    serial_number: Mapped[str] = mapped_column(String(100), unique=True, nullable=False, index=True)
    facility_id: Mapped[str | None] = mapped_column(String(100), nullable=True, index=True)
    region: Mapped[str | None] = mapped_column(String(100), nullable=True, index=True)
    status: Mapped[DroneStatus] = mapped_column(
        Enum(DroneStatus, name="drone_status"),
        default=DroneStatus.active,
        nullable=False,
    )
    model: Mapped[str | None] = mapped_column(String(200), nullable=True)
