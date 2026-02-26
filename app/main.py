"""FastAPI application factory."""

from __future__ import annotations

from contextlib import asynccontextmanager

import redis.asyncio as aioredis
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.core.config import settings
from app.core.logging import get_logger, setup_logging, setup_sentry
from app.core.metrics import setup_prometheus
from app.core.middleware import AuditMiddleware, RateLimitMiddleware, RequestIdMiddleware

logger = get_logger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Startup / shutdown lifecycle."""
    setup_logging()
    setup_sentry()
    logger.info("app_starting", env=settings.app_env)

    # Verify Redis connectivity
    try:
        r = aioredis.from_url(settings.redis_url)
        await r.ping()
        await r.aclose()
        logger.info("redis_connected")
    except Exception:
        logger.warning("redis_unavailable_at_startup")

    yield

    logger.info("app_shutting_down")


def create_app() -> FastAPI:
    """Build and configure the FastAPI application."""
    app = FastAPI(
        title="Drone Security Monitoring Platform",
        description="Production-ready backend for drone-based security monitoring",
        version="1.0.0",
        docs_url="/docs" if settings.debug else None,
        redoc_url="/redoc" if settings.debug else None,
        lifespan=lifespan,
    )

    # ── CORS ──
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    # ── Custom middleware (order matters: outermost first) ──
    app.add_middleware(RequestIdMiddleware)
    app.add_middleware(RateLimitMiddleware)
    app.add_middleware(AuditMiddleware)

    # ── Prometheus metrics ──
    setup_prometheus(app)

    # ── REST API routes ──
    from app.api.v1.router import api_router, health_root_router

    app.include_router(api_router)
    app.include_router(health_root_router)

    # ── WebSocket routes ──
    from app.websocket.alerts_ws import router as ws_router
    from app.websocket.video_ws import router as video_router

    app.include_router(ws_router)
    app.include_router(video_router)

    return app


app = create_app()
