"""WebSocket endpoint for real-time video streaming."""

from __future__ import annotations

import asyncio
import logging

import redis.asyncio as aioredis
from fastapi import APIRouter, WebSocket, WebSocketDisconnect

from app.core.config import settings
from app.core.database import async_session_factory
from app.core.dependencies import get_ws_user

logger = logging.getLogger(__name__)

router = APIRouter()

@router.websocket("/ws/video")
async def video_websocket(websocket: WebSocket, role: str = "viewer", drone_id: str = ""):
    """
    WebSocket endpoint for real-time video streaming.
    
    Authentication: JWT via query param `token` or Authorization header.
    
    Roles:
      - `edge`: The edge device sending frames. Publishes to Redis.
      - `viewer`: The dashboard receiving frames. Subscribes from Redis.
    """
    # Authenticate
    async with async_session_factory() as db:
        user = await get_ws_user(websocket, db)

    if not user:
        await websocket.close(code=4001, reason="Authentication required")
        return

    if not drone_id:
        await websocket.close(code=4000, reason="drone_id is required")
        return

    await websocket.accept()
    
    redis_client = aioredis.from_url(settings.redis_url, decode_responses=False)
    channel = f"video:{drone_id}"

    if role == "edge":
        # Edge device sends frames to backend, backend publishes to Redis
        try:
            while True:
                # Receive frame as text, expected to be base64 string
                frame_data = await websocket.receive_text()
                await redis_client.publish(channel, frame_data)
        except WebSocketDisconnect:
            pass
        except Exception as e:
            logger.warning("edge_video_ws_error", error=str(e))
        finally:
            await redis_client.aclose()
            
    else:
        # Viewer (dashboard) receives frames from Redis
        pubsub = redis_client.pubsub()
        await pubsub.subscribe(channel)

        async def redis_listener():
            try:
                async for message in pubsub.listen():
                    if message["type"] == "message":
                        try:
                            # message["data"] is bytes in decode_responses=False
                            # but publish sends string, so redis gives bytes
                            if isinstance(message["data"], bytes):
                                await websocket.send_text(message["data"].decode("utf-8"))
                            else:
                                await websocket.send_text(message["data"])
                        except Exception:
                            break
            except asyncio.CancelledError:
                pass

        listener_task = asyncio.create_task(redis_listener())
        
        try:
            while True:
                data = await websocket.receive_text()
                if data == "ping":
                    await websocket.send_text("pong")
        except WebSocketDisconnect:
            pass
        finally:
            listener_task.cancel()
            await pubsub.unsubscribe(channel)
            await pubsub.aclose()
            await redis_client.aclose()
