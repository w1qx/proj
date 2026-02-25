"""Health check endpoints for liveness and readiness probes."""

from __future__ import annotations

import redis.asyncio as aioredis
from fastapi import APIRouter
from sqlalchemy import text

from app.core.config import settings
from app.core.database import async_session_factory
from app.schemas.common import HealthResponse, ReadinessResponse

router = APIRouter(tags=["Health"])


@router.get("/health", response_model=HealthResponse)
async def health_check():
    """Liveness probe — confirms the process is running."""
    return HealthResponse(status="ok", version="1.0.0")


@router.get("/ready", response_model=ReadinessResponse)
async def readiness_check():
    """Readiness probe — checks database and Redis connectivity."""
    db_status = "ok"
    redis_status = "ok"

    # Check database
    try:
        async with async_session_factory() as session:
            await session.execute(text("SELECT 1"))
    except Exception:
        db_status = "unavailable"

    # Check Redis
    try:
        r = aioredis.from_url(settings.redis_url)
        await r.ping()
        await r.aclose()
    except Exception:
        redis_status = "unavailable"

    overall = "ok" if db_status == "ok" and redis_status == "ok" else "degraded"
    return ReadinessResponse(status=overall, database=db_status, redis=redis_status)
