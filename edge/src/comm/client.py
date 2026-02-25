"""REST client for backend API communication."""

from __future__ import annotations

import asyncio
import logging
import time
from datetime import UTC, datetime

import httpx

from src.config import BackendConfig

logger = logging.getLogger(__name__)


class BackendClient:
    """
    Async HTTP client for the drone security backend.

    Handles JWT authentication, telemetry posting, batch upload,
    and retries with exponential backoff.
    """

    def __init__(self, config: BackendConfig):
        self.cfg = config
        self._token: str | None = config.auth.token
        self._token_expires: float = 0
        self._client = httpx.AsyncClient(
            base_url=config.base_url,
            timeout=httpx.Timeout(30.0, connect=10.0),
        )

    async def _ensure_token(self) -> str:
        """Login and cache JWT token."""
        if self._token and time.time() < self._token_expires:
            return self._token

        try:
            resp = await self._client.post(
                "/api/v1/auth/login",
                json={
                    "username": self.cfg.auth.username,
                    "password": self.cfg.auth.password,
                },
            )
            resp.raise_for_status()
            data = resp.json()
            self._token = data["access_token"]
            self._token_expires = time.time() + data.get("expires_in", 1800) - 60
            logger.info("Authenticated with backend")
            return self._token
        except Exception as e:
            logger.error("Authentication failed: %s", e)
            raise

    def _auth_headers(self) -> dict[str, str]:
        """Return authorization headers."""
        if self._token:
            return {"Authorization": f"Bearer {self._token}"}
        return {}

    async def post_telemetry(self, payload: dict) -> dict | None:
        """
        POST a single telemetry payload to the backend.

        Returns response data on success, None on failure.
        """
        return await self._retry_request(
            "POST",
            self.cfg.telemetry_endpoint,
            json=payload,
        )

    async def post_telemetry_batch(self, items: list[dict]) -> dict | None:
        """POST a batch of telemetry items."""
        return await self._retry_request(
            "POST",
            self.cfg.batch_endpoint,
            json={"items": items},
        )

    async def upload_media(self, file_path: str, content_type: str = "image/jpeg") -> dict | None:
        """Upload a media file via multipart form."""
        try:
            await self._ensure_token()
            with open(file_path, "rb") as f:
                files = {"file": (file_path.split("/")[-1], f, content_type)}
                resp = await self._client.post(
                    self.cfg.media_upload_endpoint,
                    files=files,
                    headers=self._auth_headers(),
                )
                resp.raise_for_status()
                return resp.json()
        except Exception as e:
            logger.error("Media upload failed: %s", e)
            return None

    async def _retry_request(self, method: str, url: str, **kwargs) -> dict | None:
        """Execute an HTTP request with exponential backoff retry."""
        delay = self.cfg.retry.base_delay

        for attempt in range(1, self.cfg.retry.max_attempts + 1):
            try:
                await self._ensure_token()
                kwargs.setdefault("headers", {}).update(self._auth_headers())
                resp = await self._client.request(method, url, **kwargs)
                resp.raise_for_status()
                return resp.json()
            except httpx.HTTPStatusError as e:
                if e.response.status_code == 401:
                    self._token = None  # Force re-auth
                logger.warning(
                    "Request failed (attempt %d/%d): %s %s → %s",
                    attempt, self.cfg.retry.max_attempts, method, url, e,
                )
            except (httpx.ConnectError, httpx.TimeoutException) as e:
                logger.warning(
                    "Connection failed (attempt %d/%d): %s",
                    attempt, self.cfg.retry.max_attempts, e,
                )
            except Exception as e:
                logger.error("Unexpected error: %s", e)
                return None

            if attempt < self.cfg.retry.max_attempts:
                await asyncio.sleep(delay)
                delay = min(delay * self.cfg.retry.backoff_factor, self.cfg.retry.max_delay)

        return None  # All retries exhausted

    @property
    def is_connected(self) -> bool:
        return self._token is not None

    async def close(self) -> None:
        await self._client.aclose()
