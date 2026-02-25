"""Alert engine — evaluates rules, deduplicates, persists, and broadcasts."""

from __future__ import annotations

import json
from datetime import UTC, datetime

import redis.asyncio as aioredis
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.logging import get_logger
from app.core.metrics import ALERTS_CREATED
from app.models.alert import Alert, AlertSeverity
from app.services.alerts.rules import (
    AlertCandidate,
    BatteryLowRule,
    CrowdDetectionRule,
    FireDetectionRule,
    GeofenceRule,
    VehicleScheduleRule,
    WeaponDetectionRule,
)

logger = get_logger(__name__)


class AlertEngine:
    """Evaluate telemetry against registered rules, with dedup + broadcast."""

    def __init__(self, restricted_zones: list[dict] | None = None):
        self.rules = [
            BatteryLowRule(),
            CrowdDetectionRule(),
            FireDetectionRule(),
            WeaponDetectionRule(),
            VehicleScheduleRule(),
            GeofenceRule(restricted_zones=restricted_zones),
        ]

    async def evaluate(
        self,
        telemetry_dict: dict,
        detections_list: list[dict],
        db: AsyncSession,
        redis_client: aioredis.Redis | None = None,
    ) -> list[Alert]:
        """
        Run all rules. For each hit:
        1. Check dedup key in Redis (cooldown).
        2. Persist Alert to DB.
        3. Publish to Redis pub/sub channels.
        """
        created_alerts: list[Alert] = []
        drone_id = telemetry_dict.get("drone_id")
        mission_id = telemetry_dict.get("mission_id")

        for rule in self.rules:
            try:
                candidate: AlertCandidate | None = rule.evaluate(
                    telemetry_dict, detections_list
                )
            except Exception:
                logger.exception("rule_evaluation_error", rule=type(rule).__name__)
                continue

            if candidate is None:
                continue

            # ── Dedup check via Redis ──
            if redis_client:
                dedup_key = f"alert_dedup:{drone_id}:{candidate.rule_type}"
                already_fired = await redis_client.get(dedup_key)
                if already_fired:
                    logger.debug(
                        "alert_deduplicated",
                        rule=candidate.rule_type,
                        drone_id=str(drone_id),
                    )
                    continue
                # Set cooldown
                await redis_client.setex(
                    dedup_key,
                    settings.alert_cooldown_seconds,
                    "1",
                )

            # ── Persist ──
            alert = Alert(
                drone_id=drone_id,
                mission_id=mission_id,
                severity=AlertSeverity(candidate.severity),
                rule_type=candidate.rule_type,
                title=candidate.title,
                description=candidate.description,
                evidence=candidate.evidence,
            )
            db.add(alert)
            await db.flush()
            await db.refresh(alert)
            created_alerts.append(alert)

            ALERTS_CREATED.labels(
                severity=candidate.severity,
                rule_type=candidate.rule_type,
            ).inc()

            # ── Publish to Redis pub/sub ──
            if redis_client:
                payload = json.dumps({
                    "alert_id": str(alert.id),
                    "severity": candidate.severity,
                    "rule_type": candidate.rule_type,
                    "title": candidate.title,
                    "drone_id": str(drone_id),
                    "mission_id": str(mission_id) if mission_id else None,
                    "timestamp": datetime.now(UTC).isoformat(),
                })
                await redis_client.publish(f"alerts:{drone_id}", payload)
                await redis_client.publish("alerts:global", payload)
                logger.info(
                    "alert_published",
                    alert_id=str(alert.id),
                    rule=candidate.rule_type,
                    severity=candidate.severity,
                )

        return created_alerts
