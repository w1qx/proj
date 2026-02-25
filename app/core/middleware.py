"""Middleware: rate limiting, request-ID injection, audit logging."""

from __future__ import annotations

import time
import uuid

import redis.asyncio as aioredis
from fastapi import Request, Response
from starlette.middleware.base import BaseHTTPMiddleware, RequestResponseEndpoint

from app.core.config import settings
from app.core.logging import get_logger

logger = get_logger(__name__)


class RequestIdMiddleware(BaseHTTPMiddleware):
    """Inject a unique X-Request-ID into every request/response."""

    async def dispatch(self, request: Request, call_next: RequestResponseEndpoint) -> Response:
        request_id = request.headers.get("X-Request-ID", str(uuid.uuid4()))
        request.state.request_id = request_id
        response = await call_next(request)
        response.headers["X-Request-ID"] = request_id
        return response


class RateLimitMiddleware(BaseHTTPMiddleware):
    """Token-bucket rate limiter backed by Redis."""

    def __init__(self, app, redis_url: str | None = None):  # noqa: ANN001
        super().__init__(app)
        self._redis_url = redis_url or settings.redis_url
        self._redis: aioredis.Redis | None = None

    async def _get_redis(self) -> aioredis.Redis:
        if self._redis is None:
            self._redis = aioredis.from_url(self._redis_url, decode_responses=True)
        return self._redis

    async def dispatch(self, request: Request, call_next: RequestResponseEndpoint) -> Response:
        # Skip rate-limiting for health endpoints
        if request.url.path in ("/health", "/ready", "/metrics"):
            return await call_next(request)

        # Identify client: use drone token sub, or fall back to IP
        client_key = request.client.host if request.client else "unknown"
        if hasattr(request.state, "user_id"):
            client_key = f"user:{request.state.user_id}"

        redis = await self._get_redis()
        rate_key = f"rl:{client_key}:{int(time.time()) // 60}"

        try:
            current = await redis.incr(rate_key)
            if current == 1:
                await redis.expire(rate_key, 60)

            if current > settings.rate_limit_per_minute:
                return Response(
                    content='{"detail":"Rate limit exceeded"}',
                    status_code=429,
                    media_type="application/json",
                    headers={"Retry-After": "60"},
                )
        except Exception:
            # If Redis is down, allow the request through
            logger.warning("rate_limit_redis_error", client=client_key)

        return await call_next(request)


class AuditMiddleware(BaseHTTPMiddleware):
    """Log sensitive actions (mutations) for audit trail."""

    AUDITED_METHODS = {"POST", "PUT", "PATCH", "DELETE"}

    async def dispatch(self, request: Request, call_next: RequestResponseEndpoint) -> Response:
        response = await call_next(request)

        if request.method in self.AUDITED_METHODS:
            user_id = getattr(request.state, "user_id", None)
            logger.info(
                "audit_log",
                method=request.method,
                path=str(request.url.path),
                status=response.status_code,
                user_id=str(user_id) if user_id else None,
                ip=request.client.host if request.client else None,
                request_id=getattr(request.state, "request_id", None),
            )

        return response
