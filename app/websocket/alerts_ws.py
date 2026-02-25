"""WebSocket endpoint for real-time alerts via Redis pub/sub."""

from __future__ import annotations

import asyncio

import redis.asyncio as aioredis
from fastapi import APIRouter, WebSocket, WebSocketDisconnect

from app.core.config import settings
from app.core.database import async_session_factory
from app.core.dependencies import get_ws_user
from app.core.logging import get_logger
from app.core.metrics import WS_CONNECTIONS
from app.websocket.manager import ConnectionManager, WSClient, manager

logger = get_logger(__name__)

router = APIRouter()


@router.websocket("/ws/alerts")
async def alerts_websocket(websocket: WebSocket):
    """
    WebSocket endpoint for real-time alert streaming.

    Authentication: JWT via query param `token` or Authorization header.
    Filters: query params `drone_id`, `facility`, `region`.
    """
    # ── Authenticate ──
    async with async_session_factory() as db:
        user = await get_ws_user(websocket, db)

    if not user:
        await websocket.close(code=4001, reason="Authentication required")
        return

    # ── Parse filters ──
    filters = {}
    if drone_id := websocket.query_params.get("drone_id"):
        filters["drone_id"] = drone_id
    if facility := websocket.query_params.get("facility"):
        filters["facility"] = facility
    if region := websocket.query_params.get("region"):
        filters["region"] = region

    client = WSClient(
        websocket=websocket,
        user_id=str(user.id),
        filters=filters,
    )

    await manager.connect(client)
    WS_CONNECTIONS.inc()

    # ── Redis subscriber task ──
    redis_sub = aioredis.from_url(settings.redis_url, decode_responses=True)
    pubsub = redis_sub.pubsub()

    # Subscribe to relevant channels
    channels = ["alerts:global"]
    if "drone_id" in filters:
        channels.append(f"alerts:{filters['drone_id']}")

    await pubsub.subscribe(*channels)

    async def redis_listener():
        """Forward Redis pub/sub messages to this WebSocket client."""
        try:
            async for message in pubsub.listen():
                if message["type"] == "message":
                    channel = message["channel"]
                    data = message["data"]
                    if ConnectionManager._matches_channel(client, channel):
                        try:
                            await websocket.send_text(data)
                        except Exception:
                            break
        except asyncio.CancelledError:
            pass

    listener_task = asyncio.create_task(redis_listener())

    try:
        # Keep connection alive — listen for client pings/commands
        while True:
            data = await websocket.receive_text()
            # Clients can send "ping" to keep alive
            if data.strip().lower() == "ping":
                await websocket.send_text("pong")
    except WebSocketDisconnect:
        logger.info("ws_client_disconnected", user_id=str(user.id))
    except Exception as e:
        logger.warning("ws_error", user_id=str(user.id), error=str(e))
    finally:
        listener_task.cancel()
        await pubsub.unsubscribe(*channels)
        await pubsub.aclose()
        await redis_sub.aclose()
        await manager.disconnect(client)
