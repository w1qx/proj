"""Telemetry ingestion endpoint."""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.dependencies import get_current_user
from app.core.logging import get_logger
from app.core.metrics import TELEMETRY_INGESTED
from app.models.telemetry import Detection, TelemetryLog
from app.models.user import User
from app.schemas.common import MessageResponse
from app.schemas.telemetry import TelemetryBatchIngest, TelemetryIngest, TelemetryResponse

logger = get_logger(__name__)

router = APIRouter(prefix="/drone", tags=["Telemetry"])


async def _persist_telemetry(payload: TelemetryIngest, db: AsyncSession) -> TelemetryLog:
    """Validate, persist a single telemetry record + detections."""
    telemetry = TelemetryLog(
        drone_id=payload.drone_id,
        mission_id=payload.mission_id,
        timestamp=payload.timestamp,
        lat=payload.gps.lat,
        lon=payload.gps.lon,
        alt=payload.gps.alt,
        hdop=payload.gps.hdop,
        battery_level=payload.battery_level,
        velocity=payload.velocity,
        heading=payload.heading,
        camera_frame_id=payload.camera_frame_id,
    )
    db.add(telemetry)
    await db.flush()

    for det in payload.detections:
        detection = Detection(
            telemetry_id=telemetry.id,
            type=det.type,
            confidence=det.confidence,
            bbox=det.bbox,
            bbox_rel=det.bbox_rel,
            size=det.size,
            extra_meta=det.extra_meta,
        )
        db.add(detection)

    TELEMETRY_INGESTED.labels(drone_id=str(payload.drone_id)).inc()
    return telemetry


@router.post(
    "/telemetry",
    response_model=TelemetryResponse,
    status_code=status.HTTP_201_CREATED,
)
async def ingest_telemetry(
    payload: TelemetryIngest,
    db: Annotated[AsyncSession, Depends(get_db)],
    _user: Annotated[User, Depends(get_current_user)],
):
    """
    Ingest a single telemetry payload from a drone.

    Persists TelemetryLog + linked Detection records, then dispatches
    the alert evaluation background task.
    """
    telemetry = await _persist_telemetry(payload, db)
    await db.flush()
    await db.refresh(telemetry)

    # Dispatch alert evaluation in background (Celery)
    try:
        from app.workers.tasks import evaluate_alerts_task

        evaluate_alerts_task.delay(str(telemetry.id))
    except Exception:
        logger.warning("celery_dispatch_failed", telemetry_id=str(telemetry.id))

    return TelemetryResponse(
        id=telemetry.id,
        drone_id=telemetry.drone_id,
        timestamp=telemetry.timestamp,
        lat=telemetry.lat,
        lon=telemetry.lon,
        alt=telemetry.alt,
        battery_level=telemetry.battery_level,
        detection_count=len(payload.detections),
        created_at=telemetry.created_at,
    )


@router.post(
    "/telemetry/batch",
    response_model=MessageResponse,
    status_code=status.HTTP_201_CREATED,
)
async def ingest_telemetry_batch(
    payload: TelemetryBatchIngest,
    db: Annotated[AsyncSession, Depends(get_db)],
    _user: Annotated[User, Depends(get_current_user)],
):
    """
    Ingest a batch of telemetry payloads (for offline cache uploads).
    """
    count = 0
    for item in payload.items:
        telemetry = await _persist_telemetry(item, db)
        count += 1
        try:
            from app.workers.tasks import evaluate_alerts_task

            evaluate_alerts_task.delay(str(telemetry.id))
        except Exception:
            pass

    return MessageResponse(message=f"Ingested {count} telemetry records")
