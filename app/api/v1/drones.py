"""Drone registry endpoints."""

from __future__ import annotations

import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.dependencies import get_current_user, require_role
from app.models.drone import Drone
from app.models.user import User
from app.schemas.drone import DroneRegister, DroneResponse

router = APIRouter(prefix="/drones", tags=["Drones"])


@router.get("", response_model=list[DroneResponse])
async def list_drones(
    db: Annotated[AsyncSession, Depends(get_db)],
    _user: Annotated[User, Depends(get_current_user)],
    facility_id: str | None = None,
    region: str | None = None,
):
    """List all registered drones with optional filters."""
    query = select(Drone)
    if facility_id:
        query = query.where(Drone.facility_id == facility_id)
    if region:
        query = query.where(Drone.region == region)
    query = query.order_by(Drone.created_at.desc())

    result = await db.execute(query)
    return result.scalars().all()


@router.get("/{drone_id}", response_model=DroneResponse)
async def get_drone(
    drone_id: uuid.UUID,
    db: Annotated[AsyncSession, Depends(get_db)],
    _user: Annotated[User, Depends(get_current_user)],
):
    """Get a single drone by ID."""
    result = await db.execute(select(Drone).where(Drone.id == drone_id))
    drone = result.scalar_one_or_none()
    if not drone:
        raise HTTPException(status_code=404, detail="Drone not found")
    return drone


@router.post("", response_model=DroneResponse, status_code=status.HTTP_201_CREATED)
async def register_drone(
    body: DroneRegister,
    db: Annotated[AsyncSession, Depends(get_db)],
    _admin: Annotated[User, Depends(require_role("admin"))],
):
    """Register a new drone (admin only)."""
    existing = await db.execute(
        select(Drone).where(Drone.serial_number == body.serial_number)
    )
    if existing.scalar_one_or_none():
        raise HTTPException(status_code=409, detail="Serial number already registered")

    drone = Drone(**body.model_dump())
    db.add(drone)
    await db.flush()
    await db.refresh(drone)
    return drone
