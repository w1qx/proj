"""Aggregate API v1 router."""

from __future__ import annotations

from fastapi import APIRouter

from app.api.v1.alerts import router as alerts_router
from app.api.v1.auth import router as auth_router
from app.api.v1.drones import router as drones_router
from app.api.v1.health import router as health_router
from app.api.v1.media import router as media_router
from app.api.v1.missions import router as missions_router
from app.api.v1.statistics import router as statistics_router
from app.api.v1.telemetry import router as telemetry_router

api_router = APIRouter(prefix="/api/v1")

api_router.include_router(auth_router)
api_router.include_router(telemetry_router)
api_router.include_router(missions_router)
api_router.include_router(drones_router)
api_router.include_router(alerts_router)
api_router.include_router(statistics_router)
api_router.include_router(media_router)

# Health routes are mounted at root level, not under /api/v1
health_root_router = health_router
