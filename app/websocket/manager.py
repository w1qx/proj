"""WebSocket connection manager — tracks and broadcasts to clients."""

from __future__ import annotations

import asyncio
from dataclasses import dataclass, field

from fastapi import WebSocket

from app.core.logging import get_logger

logger = get_logger(__name__)


@dataclass
class WSClient:
    """A connected WebSocket client with subscription filters."""
    websocket: WebSocket
    user_id: str
    filters: dict = field(default_factory=dict)  # {drone_id, facility, region}


class ConnectionManager:
    """Manage active WebSocket connections and filtered broadcasting."""

    def __init__(self):
        self._clients: list[WSClient] = []
        self._lock = asyncio.Lock()

    async def connect(self, client: WSClient) -> None:
        await client.websocket.accept()
        async with self._lock:
            self._clients.append(client)
        logger.info("ws_client_connected", user_id=client.user_id, filters=client.filters)

    async def disconnect(self, client: WSClient) -> None:
        async with self._lock:
            self._clients = [c for c in self._clients if c is not client]
        logger.info("ws_client_disconnected", user_id=client.user_id)

    async def broadcast(self, message: str, channel: str = "global") -> None:
        """Send message to all clients subscribed to the given channel."""
        async with self._lock:
            targets = list(self._clients)

        for client in targets:
            if self._matches_channel(client, channel):
                try:
                    await client.websocket.send_text(message)
                except Exception:
                    await self.disconnect(client)

    @staticmethod
    def _matches_channel(client: WSClient, channel: str) -> bool:
        """Check if a client should receive messages from a given channel."""
        # Global channel = everyone
        if channel == "alerts:global":
            return True
        # Channel format: "alerts:{drone_id}"
        if channel.startswith("alerts:"):
            drone_id = channel.split(":", 1)[1]
            # If client filters by drone_id, check match
            filter_drone = client.filters.get("drone_id")
            if filter_drone and str(filter_drone) != drone_id:
                return False
        return True

    @property
    def active_count(self) -> int:
        return len(self._clients)


# Singleton instance
manager = ConnectionManager()
