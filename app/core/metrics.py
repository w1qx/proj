"""Prometheus metrics endpoint & custom counters."""

from __future__ import annotations

from prometheus_client import Counter, Histogram

from app.core.config import settings

# ── Custom metrics ───────────────────────────────────────────────────────────

TELEMETRY_INGESTED = Counter(
    "drone_telemetry_ingested_total",
    "Total number of telemetry payloads ingested",
    ["drone_id"],
)

ALERTS_CREATED = Counter(
    "drone_alerts_created_total",
    "Total alerts created",
    ["severity", "rule_type"],
)

ALERT_EVALUATION_DURATION = Histogram(
    "drone_alert_evaluation_seconds",
    "Time spent evaluating alert rules",
    buckets=[0.01, 0.025, 0.05, 0.1, 0.25, 0.5, 1.0],
)

WS_CONNECTIONS = Counter(
    "drone_ws_connections_total",
    "Total WebSocket connections established",
)


def setup_prometheus(app):  # noqa: ANN001
    """Attach prometheus-fastapi-instrumentator middleware."""
    if not settings.prometheus_enabled:
        return
    from prometheus_fastapi_instrumentator import Instrumentator

    Instrumentator(
        should_group_status_codes=True,
        should_ignore_untemplated=True,
        excluded_handlers=["/health", "/ready", "/metrics"],
    ).instrument(app).expose(app, endpoint="/metrics", include_in_schema=False)
