"""Celery tasks — alert evaluation, batch ingestion, cleanup."""

from __future__ import annotations

import asyncio
from datetime import UTC, datetime, timedelta

import redis
from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from app.core.config import settings
from app.core.logging import get_logger
from app.core.metrics import ALERT_EVALUATION_DURATION
from app.services.alerts.engine import AlertEngine
from app.workers.celery_app import celery_app

logger = get_logger(__name__)

# Celery workers need their own async engine (separate process)
_session_factory = None

def get_session_factory():
    global _session_factory
    if _session_factory is None:
        engine = create_async_engine(settings.database_url, pool_size=5)
        _session_factory = async_sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)
    return _session_factory


_loop = None

def _run_async(coro):
    """Run an async function from a sync Celery task using a global loop."""
    global _loop
    if _loop is None:
        _loop = asyncio.new_event_loop()
        asyncio.set_event_loop(_loop)
    return _loop.run_until_complete(coro)


@celery_app.task(bind=True, max_retries=3, default_retry_delay=10)
def evaluate_alerts_task(self, telemetry_id: str):
    """Evaluate alert rules for a given telemetry record."""
    _run_async(_evaluate_alerts(telemetry_id))


async def _evaluate_alerts(telemetry_id: str):
    from app.models.telemetry import Detection, TelemetryLog

    redis_client = redis.asyncio.from_url(settings.redis_url, decode_responses=True)
    Session = get_session_factory()

    async with Session() as db:
        # Load telemetry
        result = await db.execute(
            select(TelemetryLog).where(TelemetryLog.id == telemetry_id)
        )
        telemetry = result.scalar_one_or_none()
        if not telemetry:
            logger.warning("telemetry_not_found", telemetry_id=telemetry_id)
            return

        # Load detections
        det_result = await db.execute(
            select(Detection).where(Detection.telemetry_id == telemetry.id)
        )
        detections = det_result.scalars().all()

        telemetry_dict = {
            "drone_id": telemetry.drone_id,
            "mission_id": telemetry.mission_id,
            "timestamp": telemetry.timestamp.isoformat(),
            "lat": telemetry.lat,
            "lon": telemetry.lon,
            "alt": telemetry.alt,
            "battery_level": telemetry.battery_level,
            "camera_frame_id": telemetry.camera_frame_id,
        }

        detections_list = [
            {
                "id": str(d.id),
                "type": d.type,
                "confidence": d.confidence,
                "bbox": d.bbox,
            }
            for d in detections
        ]

        engine = AlertEngine()
        with ALERT_EVALUATION_DURATION.time():
            alerts = await engine.evaluate(
                telemetry_dict, detections_list, db, redis_client
            )
            await db.commit()

        if alerts:
            logger.info(
                "alerts_created",
                count=len(alerts),
                telemetry_id=telemetry_id,
            )

    await redis_client.aclose()


@celery_app.task(bind=True, max_retries=3)
def ingest_batch_telemetry(self, payload_list: list[dict]):
    """Bulk-insert a batch of telemetry payloads."""
    _run_async(_ingest_batch(payload_list))


async def _ingest_batch(payload_list: list[dict]):
    from app.models.telemetry import Detection, TelemetryLog
    Session = get_session_factory()

    async with Session() as db:
        for item in payload_list:
            telemetry = TelemetryLog(
                drone_id=item["drone_id"],
                mission_id=item.get("mission_id"),
                timestamp=item["timestamp"],
                lat=item["gps"]["lat"],
                lon=item["gps"]["lon"],
                alt=item["gps"]["alt"],
                hdop=item["gps"].get("hdop"),
                battery_level=item["battery_level"],
                velocity=item.get("velocity"),
                heading=item.get("heading"),
                camera_frame_id=item.get("camera_frame_id"),
            )
            db.add(telemetry)
            await db.flush()

            for det in item.get("detections", []):
                db.add(Detection(
                    telemetry_id=telemetry.id,
                    type=det["type"],
                    confidence=det["confidence"],
                    bbox=det.get("bbox"),
                    bbox_rel=det.get("bbox_rel"),
                    size=det.get("size"),
                    extra_meta=det.get("extra_meta"),
                ))

        await db.commit()
    logger.info("batch_ingested", count=len(payload_list))


@celery_app.task
def cleanup_old_telemetry():
    """Periodic task to clean up telemetry older than 90 days."""
    _run_async(_cleanup())


async def _cleanup():
    from app.models.telemetry import TelemetryLog

    cutoff = datetime.now(UTC) - timedelta(days=90)
    Session = get_session_factory()
    async with Session() as db:
        result = await db.execute(
            delete(TelemetryLog).where(TelemetryLog.created_at < cutoff)
        )
        await db.commit()
        logger.info("telemetry_cleanup", deleted=result.rowcount)
