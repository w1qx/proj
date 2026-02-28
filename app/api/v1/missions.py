"""Mission lifecycle endpoints."""

from __future__ import annotations

import uuid
from datetime import UTC, datetime
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.dependencies import get_current_user
from app.models.alert import Alert
from app.models.mission import Mission, MissionStatus
from app.models.telemetry import Detection, TelemetryLog
from app.models.user import User
from app.schemas.common import PaginatedResponse
from app.schemas.mission import MissionCreate, MissionEnd, MissionReport, MissionResponse, MissionStart

router = APIRouter(prefix="/missions", tags=["Missions"])


@router.post("", response_model=MissionResponse, status_code=status.HTTP_201_CREATED)
@router.post("/", response_model=MissionResponse, status_code=status.HTTP_201_CREATED, include_in_schema=False)
async def create_mission(
    body: MissionCreate,
    db: Annotated[AsyncSession, Depends(get_db)],
    current_user: Annotated[User, Depends(get_current_user)],
):
    """Create a new pending mission."""
    mission = Mission(
        drone_id=body.drone_id,
        operator_id=current_user.id,
        status=MissionStatus.pending,
        scheduled_start_time=body.scheduled_start_time,
        end_condition=body.end_condition,
        area_geojson=body.area_geojson,
        notes=body.notes,
    )
    db.add(mission)
    await db.flush()
    await db.refresh(mission)
    return mission


@router.get("", response_model=PaginatedResponse[MissionResponse])
@router.get("/", response_model=PaginatedResponse[MissionResponse], include_in_schema=False)
async def list_missions(
    db: Annotated[AsyncSession, Depends(get_db)],
    current_user: Annotated[User, Depends(get_current_user)],
    page: int = 1,
    page_size: int = 50,
):
    """List missions with pagination."""
    query = select(Mission).order_by(Mission.created_at.desc())
    
    total = await db.scalar(select(func.count()).select_from(query.subquery()))
    
    query = query.offset((page - 1) * page_size).limit(page_size)
    result = await db.execute(query)
    missions = result.scalars().all()
    
    return PaginatedResponse(
        items=list(missions),
        total=total or 0,
        page=page,
        page_size=page_size,
        pages=(total + page_size - 1) // page_size if total else 0
    )


@router.post("/start", response_model=MissionResponse, status_code=status.HTTP_201_CREATED)
async def start_mission(
    body: MissionStart,
    db: Annotated[AsyncSession, Depends(get_db)],
    current_user: Annotated[User, Depends(get_current_user)],
):
    """Start a new drone mission."""
    mission = Mission(
        drone_id=body.drone_id,
        operator_id=current_user.id,
        status=MissionStatus.active,
        started_at=datetime.now(UTC),
        area_geojson=body.area_geojson,
        notes=body.notes,
    )
    db.add(mission)
    await db.flush()
    await db.refresh(mission)
    return mission


@router.post("/{mission_id}/end", response_model=MissionResponse)
async def end_mission(
    mission_id: uuid.UUID,
    body: MissionEnd,
    db: Annotated[AsyncSession, Depends(get_db)],
    _user: Annotated[User, Depends(get_current_user)],
):
    """End an active mission."""
    result = await db.execute(select(Mission).where(Mission.id == mission_id))
    mission = result.scalar_one_or_none()
    if not mission:
        raise HTTPException(status_code=404, detail="Mission not found")
    if mission.status != MissionStatus.active:
        raise HTTPException(status_code=400, detail="Mission is not active")

    mission.status = MissionStatus.completed
    mission.ended_at = datetime.now(UTC)
    if body.area_geojson:
        mission.area_geojson = body.area_geojson
    if body.notes:
        mission.notes = body.notes

    await db.flush()
    await db.refresh(mission)
    return mission


@router.get("/{mission_id}/report", response_model=MissionReport)
async def get_mission_report(
    mission_id: uuid.UUID,
    db: Annotated[AsyncSession, Depends(get_db)],
    _user: Annotated[User, Depends(get_current_user)],
):
    """Generate a mission summary report."""
    result = await db.execute(select(Mission).where(Mission.id == mission_id))
    mission = result.scalar_one_or_none()
    if not mission:
        raise HTTPException(status_code=404, detail="Mission not found")

    # Telemetry stats
    tel_count = await db.scalar(
        select(func.count(TelemetryLog.id)).where(TelemetryLog.mission_id == mission_id)
    )

    # Detection count
    det_count = await db.scalar(
        select(func.count(Detection.id))
        .join(TelemetryLog, Detection.telemetry_id == TelemetryLog.id)
        .where(TelemetryLog.mission_id == mission_id)
    )

    # Battery usage
    battery_q = await db.execute(
        select(
            func.max(TelemetryLog.battery_level),
            func.min(TelemetryLog.battery_level),
        ).where(TelemetryLog.mission_id == mission_id)
    )
    battery_row = battery_q.one_or_none()
    battery_start = battery_row[0] if battery_row else None
    battery_end = battery_row[1] if battery_row else None

    # Alerts by severity
    alert_rows = await db.execute(
        select(Alert.severity, func.count(Alert.id))
        .where(Alert.mission_id == mission_id)
        .group_by(Alert.severity)
    )
    events_by_severity = {row[0].value: row[1] for row in alert_rows}

    # Duration
    duration = None
    if mission.started_at and mission.ended_at:
        duration = (mission.ended_at - mission.started_at).total_seconds()

    return MissionReport(
        mission_id=mission.id,
        drone_id=mission.drone_id,
        operator_id=mission.operator_id,
        status=mission.status.value,
        started_at=mission.started_at,
        ended_at=mission.ended_at,
        duration_seconds=duration,
        area_geojson=mission.area_geojson,
        total_detections=det_count or 0,
        events_by_severity=events_by_severity,
        battery_start=battery_start,
        battery_end=battery_end,
        battery_usage=(battery_start - battery_end) if battery_start and battery_end else None,
        telemetry_count=tel_count or 0,
    )

@router.delete("/{mission_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_mission(
    mission_id: uuid.UUID,
    db: Annotated[AsyncSession, Depends(get_db)],
    current_user: Annotated[User, Depends(get_current_user)],
):
    """Delete a mission."""
    result = await db.execute(select(Mission).where(Mission.id == mission_id))
    mission = result.scalar_one_or_none()
    if not mission:
        raise HTTPException(status_code=404, detail="Mission not found")
    
    # We allow deleting any mission. Ideally, active missions would be aborted first, but for now we delete.
    await db.delete(mission)
    await db.flush()
