"""Unit tests for the decision engine."""

from __future__ import annotations

import time

import pytest

from src.config import RulesConfig
from src.decision_engine import DecisionEngine, ThreatEvent
from src.detector.base import Detection


@pytest.fixture
def engine():
    config = RulesConfig(
        battery_threshold=20,
        crowd_threshold=3,
        fire_types=["fire", "smoke"],
        weapon_types=["weapon"],
        vehicle_allowed_start="06:00",
        vehicle_allowed_end="22:00",
        cooldown_seconds=0,  # Disable cooldown for tests
    )
    return DecisionEngine(config)


class TestBatteryRule:
    def test_fires_below_threshold(self, engine):
        events = engine.evaluate([], [], {"battery_level": 15.0})
        battery_events = [e for e in events if e.rule_type == "battery_low"]
        assert len(battery_events) == 1
        assert battery_events[0].severity == "OPERATIONAL"

    def test_does_not_fire_above_threshold(self, engine):
        events = engine.evaluate([], [], {"battery_level": 80.0})
        battery_events = [e for e in events if e.rule_type == "battery_low"]
        assert len(battery_events) == 0

    def test_fires_at_zero(self, engine):
        events = engine.evaluate([], [], {"battery_level": 0.0})
        battery_events = [e for e in events if e.rule_type == "battery_low"]
        assert len(battery_events) == 1


class TestFireRule:
    def test_fires_on_fire(self, engine):
        dets = [Detection(class_id=2, class_name="fire", confidence=0.95, bbox=(0, 0, 50, 50))]
        events = engine.evaluate(dets, [], {"battery_level": 100})
        fire_events = [e for e in events if e.rule_type == "fire_detected"]
        assert len(fire_events) == 1
        assert fire_events[0].severity == "CRITICAL"

    def test_fires_on_smoke(self, engine):
        dets = [Detection(class_id=3, class_name="smoke", confidence=0.8, bbox=(0, 0, 50, 50))]
        events = engine.evaluate(dets, [], {"battery_level": 100})
        fire_events = [e for e in events if e.rule_type == "fire_detected"]
        assert len(fire_events) == 1

    def test_ignores_other_classes(self, engine):
        dets = [Detection(class_id=0, class_name="person", confidence=0.9, bbox=(0, 0, 50, 50))]
        events = engine.evaluate(dets, [], {"battery_level": 100})
        fire_events = [e for e in events if e.rule_type == "fire_detected"]
        assert len(fire_events) == 0


class TestWeaponRule:
    def test_fires_on_weapon(self, engine):
        dets = [Detection(class_id=4, class_name="weapon", confidence=0.92, bbox=(0, 0, 50, 50))]
        events = engine.evaluate(dets, [], {"battery_level": 100})
        weapon_events = [e for e in events if e.rule_type == "weapon_detected"]
        assert len(weapon_events) == 1
        assert weapon_events[0].severity == "CRITICAL"


class TestCrowdRule:
    def test_fires_above_threshold(self, engine):
        dets = [
            Detection(class_id=0, class_name="person", confidence=0.9, bbox=(i * 50, 0, i * 50 + 40, 100))
            for i in range(5)
        ]
        events = engine.evaluate(dets, [], {"battery_level": 100})
        crowd_events = [e for e in events if e.rule_type == "crowd_detected"]
        assert len(crowd_events) == 1
        assert crowd_events[0].severity == "HIGH"

    def test_does_not_fire_below_threshold(self, engine):
        dets = [
            Detection(class_id=0, class_name="person", confidence=0.9, bbox=(0, 0, 50, 100)),
            Detection(class_id=0, class_name="person", confidence=0.8, bbox=(100, 0, 150, 100)),
        ]
        events = engine.evaluate(dets, [], {"battery_level": 100})
        crowd_events = [e for e in events if e.rule_type == "crowd_detected"]
        assert len(crowd_events) == 0


class TestVehicleScheduleRule:
    def test_fires_outside_hours(self, engine):
        dets = [Detection(class_id=1, class_name="vehicle", confidence=0.9, bbox=(0, 0, 100, 100))]
        events = engine.evaluate(dets, [], {"battery_level": 100, "timestamp": "2024-01-15T23:30:00"})
        vehicle_events = [e for e in events if e.rule_type == "vehicle_outside_schedule"]
        assert len(vehicle_events) == 1
        assert vehicle_events[0].severity == "MEDIUM"

    def test_does_not_fire_during_hours(self, engine):
        dets = [Detection(class_id=1, class_name="vehicle", confidence=0.9, bbox=(0, 0, 100, 100))]
        events = engine.evaluate(dets, [], {"battery_level": 100, "timestamp": "2024-01-15T12:00:00"})
        vehicle_events = [e for e in events if e.rule_type == "vehicle_outside_schedule"]
        assert len(vehicle_events) == 0


class TestGeofenceRule:
    def test_fires_inside_zone(self):
        config = RulesConfig(
            cooldown_seconds=0,
            geofences=[{
                "name": "Restricted Zone",
                "geometry": {
                    "type": "Polygon",
                    "coordinates": [[[55.0, 25.0], [55.5, 25.0], [55.5, 25.5], [55.0, 25.5], [55.0, 25.0]]],
                },
            }],
        )
        engine = DecisionEngine(config)
        dets = [Detection(class_id=0, class_name="person", confidence=0.9, bbox=(0, 0, 50, 50))]
        events = engine.evaluate(dets, [], {"battery_level": 100, "lat": 25.2, "lon": 55.2})
        geo_events = [e for e in events if e.rule_type == "geofence_violation"]
        assert len(geo_events) == 1
        assert geo_events[0].severity == "HIGH"

    def test_does_not_fire_outside_zone(self):
        config = RulesConfig(
            cooldown_seconds=0,
            geofences=[{
                "name": "Restricted Zone",
                "geometry": {
                    "type": "Polygon",
                    "coordinates": [[[55.0, 25.0], [55.5, 25.0], [55.5, 25.5], [55.0, 25.5], [55.0, 25.0]]],
                },
            }],
        )
        engine = DecisionEngine(config)
        events = engine.evaluate([], [], {"battery_level": 100, "lat": 30.0, "lon": 60.0})
        geo_events = [e for e in events if e.rule_type == "geofence_violation"]
        assert len(geo_events) == 0


class TestCooldown:
    def test_cooldown_prevents_repeated_alerts(self):
        config = RulesConfig(cooldown_seconds=300, battery_threshold=20)
        engine = DecisionEngine(config)

        # First evaluation should trigger
        events1 = engine.evaluate([], [], {"battery_level": 10})
        battery1 = [e for e in events1 if e.rule_type == "battery_low"]
        assert len(battery1) == 1

        # Second evaluation within cooldown should NOT trigger
        events2 = engine.evaluate([], [], {"battery_level": 10})
        battery2 = [e for e in events2 if e.rule_type == "battery_low"]
        assert len(battery2) == 0


class TestThreatEvent:
    def test_event_fields(self):
        event = ThreatEvent(
            rule_type="test_rule",
            severity="HIGH",
            title="Test Alert",
            description="Test description",
            evidence={"key": "value"},
        )
        assert event.rule_type == "test_rule"
        assert event.severity == "HIGH"
        assert event.timestamp > 0
