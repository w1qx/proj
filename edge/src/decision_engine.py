"""Threat decision engine — evaluate configurable rules against detections."""

from __future__ import annotations

import logging
import time
from dataclasses import dataclass, field
from datetime import datetime, time as dt_time

from src.config import RulesConfig
from src.detector.base import Detection
from src.tracker.track import STrack

logger = logging.getLogger(__name__)


@dataclass
class ThreatEvent:
    """A triggered alert event with evidence."""
    rule_type: str
    severity: str          # LOW | MEDIUM | HIGH | CRITICAL | OPERATIONAL
    title: str
    description: str
    evidence: dict = field(default_factory=dict)
    timestamp: float = field(default_factory=time.time)


class DecisionEngine:
    """
    Evaluate threat rules against detections, tracks, and telemetry.

    Rules:
    1. Geofence violation → HIGH
    2. Crowd (person count > N) → HIGH
    3. Fire/smoke detected → CRITICAL
    4. Weapon detected → CRITICAL
    5. Vehicle outside schedule → MEDIUM
    6. Battery low → OPERATIONAL
    """

    def __init__(self, config: RulesConfig):
        self.cfg = config
        self._cooldowns: dict[str, float] = {}  # rule_type → last_trigger_time

    def evaluate(
        self,
        detections: list[Detection],
        tracks: list[STrack],
        telemetry: dict,
    ) -> list[ThreatEvent]:
        """
        Run all rules. Returns list of ThreatEvent for each triggered rule.

        Args:
            detections: Raw detections from current frame.
            tracks: Confirmed tracks from ByteTrack.
            telemetry: Dict with keys like battery_level, lat, lon, timestamp.
        """
        events: list[ThreatEvent] = []
        now = time.time()

        # ── Battery Low ──
        battery = telemetry.get("battery_level", 100)
        event = self._check_battery(battery, now)
        if event:
            events.append(event)

        # ── Fire / Smoke ──
        event = self._check_fire(detections, now)
        if event:
            events.append(event)

        # ── Weapon ──
        event = self._check_weapon(detections, now)
        if event:
            events.append(event)

        # ── Crowd ──
        event = self._check_crowd(detections, tracks, now)
        if event:
            events.append(event)

        # ── Vehicle Schedule ──
        event = self._check_vehicle_schedule(detections, telemetry, now)
        if event:
            events.append(event)

        # ── Geofence ──
        event = self._check_geofence(telemetry, detections, now)
        if event:
            events.append(event)

        return events

    def _is_cooled_down(self, rule_type: str, now: float) -> bool:
        """Check if rule is still in cooldown period."""
        last = self._cooldowns.get(rule_type, 0)
        if now - last < self.cfg.cooldown_seconds:
            return False
        self._cooldowns[rule_type] = now
        return True

    def _check_battery(self, battery: float, now: float) -> ThreatEvent | None:
        if battery >= self.cfg.battery_threshold:
            return None
        if not self._is_cooled_down("battery_low", now):
            return None
        return ThreatEvent(
            rule_type="battery_low",
            severity="OPERATIONAL",
            title=f"Low battery: {battery:.1f}%",
            description=f"Battery at {battery:.1f}%, below threshold {self.cfg.battery_threshold}%.",
            evidence={"battery_level": battery, "threshold": self.cfg.battery_threshold},
        )

    def _check_fire(self, detections: list[Detection], now: float) -> ThreatEvent | None:
        fire_dets = [d for d in detections if d.class_name.lower() in self.cfg.fire_types]
        if not fire_dets:
            return None
        if not self._is_cooled_down("fire_detected", now):
            return None
        return ThreatEvent(
            rule_type="fire_detected",
            severity="CRITICAL",
            title="Fire/smoke detected",
            description=f"{len(fire_dets)} fire/smoke detection(s).",
            evidence={
                "count": len(fire_dets),
                "max_confidence": max(d.confidence for d in fire_dets),
                "bboxes": [d.bbox for d in fire_dets],
            },
        )

    def _check_weapon(self, detections: list[Detection], now: float) -> ThreatEvent | None:
        weapon_dets = [d for d in detections if d.class_name.lower() in self.cfg.weapon_types]
        if not weapon_dets:
            return None
        if not self._is_cooled_down("weapon_detected", now):
            return None
        return ThreatEvent(
            rule_type="weapon_detected",
            severity="CRITICAL",
            title="Weapon-like object detected",
            description=f"Weapon detected with conf {max(d.confidence for d in weapon_dets):.2f}.",
            evidence={
                "count": len(weapon_dets),
                "max_confidence": max(d.confidence for d in weapon_dets),
                "bboxes": [d.bbox for d in weapon_dets],
            },
        )

    def _check_crowd(self, detections: list[Detection], tracks: list[STrack],
                     now: float) -> ThreatEvent | None:
        # Use tracks if available, otherwise raw detections
        if tracks:
            person_count = sum(1 for t in tracks if t.class_name.lower() == "person")
        else:
            person_count = sum(1 for d in detections if d.class_name.lower() == "person")

        if person_count <= self.cfg.crowd_threshold:
            return None
        if not self._is_cooled_down("crowd_detected", now):
            return None
        return ThreatEvent(
            rule_type="crowd_detected",
            severity="HIGH",
            title=f"Crowd detected: {person_count} persons",
            description=f"{person_count} persons in frame (threshold: {self.cfg.crowd_threshold}).",
            evidence={
                "person_count": person_count,
                "threshold": self.cfg.crowd_threshold,
                "tracker_ids": [t.track_id for t in tracks if t.class_name.lower() == "person"],
            },
        )

    def _check_vehicle_schedule(self, detections: list[Detection], telemetry: dict,
                                now: float) -> ThreatEvent | None:
        vehicle_dets = [d for d in detections if d.class_name.lower() in {"vehicle", "car", "truck", "van"}]
        if not vehicle_dets:
            return None

        try:
            start = dt_time.fromisoformat(self.cfg.vehicle_allowed_start)
            end = dt_time.fromisoformat(self.cfg.vehicle_allowed_end)
        except ValueError:
            return None

        ts = telemetry.get("timestamp", time.time())
        if isinstance(ts, (int, float)):
            current_time = datetime.fromtimestamp(ts).time()
        else:
            current_time = datetime.fromisoformat(str(ts)).time()

        if start <= current_time <= end:
            return None

        if not self._is_cooled_down("vehicle_outside_schedule", now):
            return None

        return ThreatEvent(
            rule_type="vehicle_outside_schedule",
            severity="MEDIUM",
            title="Vehicle detected outside allowed hours",
            description=f"Vehicle at {current_time.isoformat()} (allowed: {self.cfg.vehicle_allowed_start}-{self.cfg.vehicle_allowed_end}).",
            evidence={
                "vehicle_count": len(vehicle_dets),
                "current_time": current_time.isoformat(),
            },
        )

    def _check_geofence(self, telemetry: dict, detections: list[Detection],
                        now: float) -> ThreatEvent | None:
        if not self.cfg.geofences:
            return None

        lat = telemetry.get("lat")
        lon = telemetry.get("lon")
        if lat is None or lon is None:
            return None

        for zone in self.cfg.geofences:
            geometry = zone.get("geometry", {})
            if geometry.get("type") != "Polygon":
                continue
            coords = geometry.get("coordinates", [[]])[0]
            if self._point_in_polygon(lon, lat, coords):
                if not self._is_cooled_down(f"geofence_{zone.get('name', 'unknown')}", now):
                    continue
                return ThreatEvent(
                    rule_type="geofence_violation",
                    severity="HIGH",
                    title=f"Inside restricted zone: {zone.get('name', 'unnamed')}",
                    description=f"Detection at ({lat:.6f}, {lon:.6f}) inside restricted area.",
                    evidence={
                        "lat": lat,
                        "lon": lon,
                        "zone_name": zone.get("name"),
                        "detection_count": len(detections),
                    },
                )
        return None

    @staticmethod
    def _point_in_polygon(x: float, y: float, polygon: list[list[float]]) -> bool:
        """Ray-casting point-in-polygon. polygon = [[lon, lat], ...]"""
        n = len(polygon)
        inside = False
        j = n - 1
        for i in range(n):
            xi, yi = polygon[i][0], polygon[i][1]
            xj, yj = polygon[j][0], polygon[j][1]
            if ((yi > y) != (yj > y)) and (x < (xj - xi) * (y - yi) / (yj - yi) + xi):
                inside = not inside
            j = i
        return inside
