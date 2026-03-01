"""Alert rules — individual rule implementations."""

from __future__ import annotations

import abc
from dataclasses import dataclass, field
from datetime import time

from app.core.config import settings


@dataclass
class AlertCandidate:
    """Result of a rule evaluation — potential alert to create."""
    rule_type: str
    severity: str  # LOW, MEDIUM, HIGH, CRITICAL, OPERATIONAL
    title: str
    description: str
    evidence: dict = field(default_factory=dict)


class BaseRule(abc.ABC):
    """Abstract rule that evaluates telemetry + detections."""

    @abc.abstractmethod
    def evaluate(
        self,
        telemetry: dict,
        detections: list[dict],
        context: dict | None = None,
    ) -> AlertCandidate | None:
        """Return an AlertCandidate if the rule fires, else None."""
        ...


class BatteryLowRule(BaseRule):
    """Fires when battery drops below configurable threshold."""

    def evaluate(self, telemetry: dict, detections: list[dict], context: dict | None = None) -> AlertCandidate | None:
        threshold = settings.alert_battery_threshold
        battery = telemetry.get("battery_level", 100)
        if battery < threshold:
            return AlertCandidate(
                rule_type="battery_low",
                severity="OPERATIONAL",
                title=f"Low battery: {battery:.1f}%",
                description=f"Drone battery at {battery:.1f}%, below threshold of {threshold}%.",
                evidence={"battery_level": battery, "threshold": threshold},
            )
        return None


class CrowdDetectionRule(BaseRule):
    """Fires when > N persons are detected in a single frame."""

    def evaluate(self, telemetry: dict, detections: list[dict], context: dict | None = None) -> AlertCandidate | None:
        threshold = settings.alert_crowd_threshold
        person_count = sum(1 for d in detections if d.get("type", "").lower() == "person")
        if person_count > threshold:
            return AlertCandidate(
                rule_type="crowd_detected",
                severity="HIGH",
                title=f"Crowd detected: {person_count} persons",
                description=f"{person_count} persons detected in frame (threshold: {threshold}).",
                evidence={
                    "person_count": person_count,
                    "threshold": threshold,
                    "detection_ids": [d.get("id") for d in detections if d.get("type", "").lower() == "person"],
                },
            )
        return None


class FireDetectionRule(BaseRule):
    """Fires on fire/smoke detection."""

    FIRE_TYPES = {"fire", "smoke", "flame"}

    def evaluate(self, telemetry: dict, detections: list[dict], context: dict | None = None) -> AlertCandidate | None:
        fire_dets = [d for d in detections if d.get("type", "").lower() in self.FIRE_TYPES]
        if fire_dets:
            return AlertCandidate(
                rule_type="fire_detected",
                severity="CRITICAL",
                title="Fire/smoke detected",
                description=f"Fire or smoke detected with {len(fire_dets)} detection(s).",
                evidence={
                    "detection_ids": [d.get("id") for d in fire_dets],
                    "types": [d.get("type") for d in fire_dets],
                },
            )
        return None


class WeaponDetectionRule(BaseRule):
    """Fires on weapon-like object detection."""

    WEAPON_TYPES = {"weapon", "gun", "knife", "rifle", "firearm", "scissors", "baseball bat", "sports bat"}

    def evaluate(self, telemetry: dict, detections: list[dict], context: dict | None = None) -> AlertCandidate | None:
        weapon_dets = [d for d in detections if d.get("type", "").lower() in self.WEAPON_TYPES]
        if weapon_dets:
            return AlertCandidate(
                rule_type="weapon_detected",
                severity="CRITICAL",
                title="Weapon-like object detected",
                description=f"Weapon-like object detected with confidence "
                f"{max(d.get('confidence', 0) for d in weapon_dets):.2f}.",
                evidence={
                    "detection_ids": [d.get("id") for d in weapon_dets],
                    "types": [d.get("type") for d in weapon_dets],
                },
            )
        return None


class VehicleScheduleRule(BaseRule):
    """Fires when a vehicle is detected outside allowed schedule."""

    def evaluate(self, telemetry: dict, detections: list[dict], context: dict | None = None) -> AlertCandidate | None:
        vehicle_dets = [d for d in detections if d.get("type", "").lower() in {"vehicle", "car", "truck", "van"}]
        if not vehicle_dets:
            return None

        # Parse allowed hours
        try:
            start = time.fromisoformat(settings.alert_vehicle_allowed_start)
            end = time.fromisoformat(settings.alert_vehicle_allowed_end)
        except (ValueError, TypeError):
            return None

        from datetime import datetime

        ts = telemetry.get("timestamp")
        if isinstance(ts, str):
            ts = datetime.fromisoformat(ts)
        if isinstance(ts, datetime):
            current_time = ts.time()
            if start <= current_time <= end:
                return None  # Within allowed hours

        return AlertCandidate(
            rule_type="vehicle_outside_schedule",
            severity="MEDIUM",
            title="Vehicle detected outside allowed hours",
            description=f"Vehicle detected outside schedule ({settings.alert_vehicle_allowed_start}-{settings.alert_vehicle_allowed_end}).",
            evidence={
                "detection_ids": [d.get("id") for d in vehicle_dets],
                "timestamp": str(telemetry.get("timestamp")),
            },
        )


class GeofenceRule(BaseRule):
    """Fires when a detection is inside a restricted geofence."""

    def __init__(self, restricted_zones: list[dict] | None = None):
        self.restricted_zones = restricted_zones or []

    def evaluate(self, telemetry: dict, detections: list[dict], context: dict | None = None) -> AlertCandidate | None:
        if not self.restricted_zones:
            return None

        lat = telemetry.get("lat")
        lon = telemetry.get("lon")
        if lat is None or lon is None:
            return None

        try:
            from shapely.geometry import Point, shape

            point = Point(lon, lat)
            for zone in self.restricted_zones:
                geom = shape(zone.get("geometry", zone))
                if geom.contains(point):
                    return AlertCandidate(
                        rule_type="geofence_violation",
                        severity="HIGH",
                        title=f"Detection inside restricted zone: {zone.get('name', 'unnamed')}",
                        description=f"Activity at ({lat}, {lon}) inside restricted geofence.",
                        evidence={
                            "lat": lat,
                            "lon": lon,
                            "zone_name": zone.get("name"),
                            "detection_count": len(detections),
                        },
                    )
        except ImportError:
            pass

        return None
