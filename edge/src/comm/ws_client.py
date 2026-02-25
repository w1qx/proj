"""WebSocket client for real-time alert push to backend."""

from __future__ import annotations

import asyncio
import json
import logging

import websockets

from src.config import BackendConfig

logger = logging.getLogger(__name__)


class AlertWSClient:
    """
    Persistent WebSocket connection for pushing immediate alerts.

    Auto-reconnects on failure. Falls back to REST if WS is unavailable.
    """

    def __init__(self, config: BackendConfig):
        self.cfg = config
        self._ws = None
        self._connected = False
        self._reconnect_delay = 1.0
        self._max_reconnect_delay = 30.0
        self._running = False

    async def connect(self, token: str) -> None:
        """Establish WebSocket connection with JWT auth."""
        ws_url = f"{self.cfg.ws_alerts_url}?token={token}"
        try:
            self._ws = await websockets.connect(
                ws_url,
                ping_interval=20,
                ping_timeout=10,
                close_timeout=5,
            )
            self._connected = True
            self._reconnect_delay = 1.0
            logger.info("WebSocket connected to %s", self.cfg.ws_alerts_url)
        except Exception as e:
            self._connected = False
            logger.warning("WebSocket connection failed: %s", e)
            raise

    async def send_alert(self, alert_data: dict) -> bool:
        """
        Send an alert payload over WebSocket.

        Returns True if sent successfully, False otherwise.
        """
        if not self._connected or not self._ws:
            logger.warning("WebSocket not connected, alert queued for REST fallback")
            return False

        try:
            payload = json.dumps(alert_data)
            await self._ws.send(payload)
            logger.debug("Alert sent via WebSocket: %s", alert_data.get("rule_type"))
            return True
        except Exception as e:
            logger.warning("WebSocket send failed: %s", e)
            self._connected = False
            return False

    async def listen(self, callback) -> None:
        """
        Listen for incoming messages from backend (commands, acks).

        Runs in a loop with auto-reconnect.
        """
        self._running = True
        while self._running:
            try:
                if not self._connected or not self._ws:
                    await asyncio.sleep(self._reconnect_delay)
                    self._reconnect_delay = min(
                        self._reconnect_delay * 2,
                        self._max_reconnect_delay,
                    )
                    continue

                async for message in self._ws:
                    try:
                        data = json.loads(message)
                        await callback(data)
                    except json.JSONDecodeError:
                        if message.strip().lower() == "pong":
                            continue
                        logger.warning("Non-JSON WebSocket message: %s", message[:100])

            except websockets.ConnectionClosed:
                logger.warning("WebSocket disconnected, will reconnect...")
                self._connected = False
            except Exception as e:
                logger.error("WebSocket listener error: %s", e)
                self._connected = False
                await asyncio.sleep(self._reconnect_delay)

    @property
    def is_connected(self) -> bool:
        return self._connected

    async def close(self) -> None:
        """Close WebSocket connection."""
        self._running = False
        if self._ws:
            await self._ws.close()
            self._ws = None
        self._connected = False
        logger.info("WebSocket closed")
