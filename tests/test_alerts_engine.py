"""Unit tests for the alert rules engine."""

from __future__ import annotations

import pytest

from app.services.alerts.rules import (
    AlertCandidate,
    BatteryLowRule,
    CrowdDetectionRule,
    FireDetectionRule,
    VehicleScheduleRule,
    WeaponDetectionRule,
)


class TestBatteryLowRule:
    def test_fires_below_threshold(self):
        rule = BatteryLowRule()
        result = rule.evaluate({"battery_level": 15.0}, [])
        assert result is not None
        assert result.severity == "OPERATIONAL"
        assert result.rule_type == "battery_low"

    def test_does_not_fire_above_threshold(self):
        rule = BatteryLowRule()
        result = rule.evaluate({"battery_level": 80.0}, [])
        assert result is None

    def test_fires_at_zero(self):
        rule = BatteryLowRule()
        result = rule.evaluate({"battery_level": 0.0}, [])
        assert result is not None


class TestCrowdDetectionRule:
    def test_fires_above_threshold(self):
        rule = CrowdDetectionRule()
        detections = [{"type": "person", "confidence": 0.9}] * 6
        result = rule.evaluate({}, detections)
        assert result is not None
        assert result.severity == "HIGH"
        assert result.rule_type == "crowd_detected"

    def test_does_not_fire_below_threshold(self):
        rule = CrowdDetectionRule()
        detections = [{"type": "person", "confidence": 0.9}] * 3
        result = rule.evaluate({}, detections)
        assert result is None

    def test_ignores_non_person_detections(self):
        rule = CrowdDetectionRule()
        detections = [{"type": "vehicle", "confidence": 0.9}] * 10
        result = rule.evaluate({}, detections)
        assert result is None


class TestFireDetectionRule:
    def test_fires_on_fire(self):
        rule = FireDetectionRule()
        result = rule.evaluate({}, [{"type": "fire", "confidence": 0.95}])
        assert result is not None
        assert result.severity == "CRITICAL"

    def test_fires_on_smoke(self):
        rule = FireDetectionRule()
        result = rule.evaluate({}, [{"type": "smoke", "confidence": 0.8}])
        assert result is not None

    def test_does_not_fire_on_other(self):
        rule = FireDetectionRule()
        result = rule.evaluate({}, [{"type": "person", "confidence": 0.9}])
        assert result is None


class TestWeaponDetectionRule:
    def test_fires_on_weapon(self):
        rule = WeaponDetectionRule()
        result = rule.evaluate({}, [{"type": "weapon", "confidence": 0.92}])
        assert result is not None
        assert result.severity == "CRITICAL"
        assert result.rule_type == "weapon_detected"

    def test_fires_on_gun(self):
        rule = WeaponDetectionRule()
        result = rule.evaluate({}, [{"type": "gun", "confidence": 0.88}])
        assert result is not None

    def test_does_not_fire_on_other(self):
        rule = WeaponDetectionRule()
        result = rule.evaluate({}, [{"type": "backpack", "confidence": 0.9}])
        assert result is None


class TestVehicleScheduleRule:
    def test_fires_outside_hours(self):
        rule = VehicleScheduleRule()
        result = rule.evaluate(
            {"timestamp": "2024-01-15T23:30:00"},
            [{"type": "vehicle", "confidence": 0.9}],
        )
        assert result is not None
        assert result.severity == "MEDIUM"

    def test_does_not_fire_during_hours(self):
        rule = VehicleScheduleRule()
        result = rule.evaluate(
            {"timestamp": "2024-01-15T12:00:00"},
            [{"type": "vehicle", "confidence": 0.9}],
        )
        assert result is None

    def test_does_not_fire_without_vehicles(self):
        rule = VehicleScheduleRule()
        result = rule.evaluate(
            {"timestamp": "2024-01-15T23:30:00"},
            [{"type": "person", "confidence": 0.9}],
        )
        assert result is None
