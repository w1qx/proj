"""Statistics endpoint — daily / weekly / monthly aggregations."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from typing import Annotated

from fastapi import APIRouter, Depends, Query
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.dependencies import get_current_user
from app.models.alert import Alert
from app.models.drone import Drone, DroneStatus
from app.models.mission import Mission, MissionStatus
from app.models.telemetry import Detection, TelemetryLog
from app.models.user import User
from app.schemas.common import StatsResponse

router = APIRouter(prefix="/statistics", tags=["Statistics"])


@router.get("", response_model=StatsResponse)
async def get_statistics(
    db: Annotated[AsyncSession, Depends(get_db)],
    _user: Annotated[User, Depends(get_current_user)],
    period: str = Query("daily", regex=r"^(daily|weekly|monthly)$"),
    detections_period: str = Query("daily", regex=r"^(daily|weekly|monthly)$"),
):
    """Return aggregated statistics for the given period."""
    now = datetime.now(UTC)
    
    # Calculate regular stats period
    if period == "daily":
        since = now - timedelta(days=1)
    elif period == "weekly":
        since = now - timedelta(weeks=1)
    else:
        since = now - timedelta(days=30)
        
    # Calculate detections specific period
    if detections_period == "daily":
        det_since = now - timedelta(days=1)
    elif detections_period == "weekly":
        det_since = now - timedelta(weeks=1)
    else:
        det_since = now - timedelta(days=30)

    # Total telemetry
    total_telemetry = await db.scalar(
        select(func.count(TelemetryLog.id)).where(TelemetryLog.created_at >= since)
    ) or 0

    # Total alerts
    total_alerts = await db.scalar(
        select(func.count(Alert.id)).where(Alert.created_at >= since)
    ) or 0

    # Alerts by severity
    severity_rows = await db.execute(
        select(Alert.severity, func.count(Alert.id))
        .where(Alert.created_at >= since)
        .group_by(Alert.severity)
    )
    alerts_by_severity = {row[0].value: row[1] for row in severity_rows}

    # Alerts by rule
    rule_rows = await db.execute(
        select(Alert.rule_type, func.count(Alert.id))
        .where(Alert.created_at >= since)
        .group_by(Alert.rule_type)
    )
    alerts_by_rule = {row[0]: row[1] for row in rule_rows}

    # Active drones
    active_drones = await db.scalar(
        select(func.count(Drone.id)).where(Drone.status == DroneStatus.active)
    ) or 0

    # Active missions
    active_missions = await db.scalar(
        select(func.count(Mission.id)).where(Mission.status == MissionStatus.active)
    ) or 0

    # Average battery
    avg_battery = await db.scalar(
        select(func.avg(TelemetryLog.battery_level)).where(TelemetryLog.created_at >= since)
    )

    # Top detection types
    from sqlalchemy import cast, String
    det_rows = await db.execute(
        select(
            Detection.type, 
            func.count(func.distinct(func.coalesce(Detection.extra_meta['tracking_id'].astext, cast(Detection.id, String))))
        )
        .join(TelemetryLog, Detection.telemetry_id == TelemetryLog.id)
        .where(TelemetryLog.created_at >= det_since)
        .group_by(Detection.type)
        .order_by(func.count(func.distinct(func.coalesce(Detection.extra_meta['tracking_id'].astext, cast(Detection.id, String)))).desc())
        .limit(10)
    )
    top_detection_types = [{"type": row[0], "count": row[1]} for row in det_rows]

    return StatsResponse(
        period=period,
        total_telemetry=total_telemetry,
        total_alerts=total_alerts,
        alerts_by_severity=alerts_by_severity,
        alerts_by_rule=alerts_by_rule,
        active_drones=active_drones,
        active_missions=active_missions,
        avg_battery=round(avg_battery, 2) if avg_battery else None,
        top_detection_types=top_detection_types,
    )
