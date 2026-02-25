"""Unit tests for Pydantic schemas."""

from __future__ import annotations

import uuid
from datetime import UTC, datetime

import pytest
from pydantic import ValidationError

from app.schemas.telemetry import DetectionItem, GPSData, TelemetryIngest


class TestGPSData:
    def test_valid_gps(self):
        gps = GPSData(lat=25.276987, lon=55.296249, alt=100.0, hdop=1.2)
        assert gps.lat == 25.276987
        assert gps.lon == 55.296249

    def test_invalid_lat_range(self):
        with pytest.raises(ValidationError):
            GPSData(lat=91.0, lon=55.0, alt=100.0)

    def test_invalid_lon_range(self):
        with pytest.raises(ValidationError):
            GPSData(lat=25.0, lon=181.0, alt=100.0)


class TestDetectionItem:
    def test_valid_detection(self):
        det = DetectionItem(type="person", confidence=0.95)
        assert det.type == "person"
        assert det.confidence == 0.95

    def test_confidence_out_of_range(self):
        with pytest.raises(ValidationError):
            DetectionItem(type="person", confidence=1.5)

    def test_negative_confidence(self):
        with pytest.raises(ValidationError):
            DetectionItem(type="person", confidence=-0.1)


class TestTelemetryIngest:
    def test_valid_payload(self):
        payload = TelemetryIngest(
            drone_id=uuid.uuid4(),
            timestamp=datetime.now(UTC),
            gps=GPSData(lat=25.0, lon=55.0, alt=50.0),
            battery_level=80.0,
            detections=[
                DetectionItem(type="person", confidence=0.9),
                DetectionItem(type="vehicle", confidence=0.85),
            ],
        )
        assert payload.battery_level == 80.0
        assert len(payload.detections) == 2

    def test_battery_out_of_range(self):
        with pytest.raises(ValidationError):
            TelemetryIngest(
                drone_id=uuid.uuid4(),
                timestamp=datetime.now(UTC),
                gps=GPSData(lat=25.0, lon=55.0, alt=50.0),
                battery_level=150.0,
            )

    def test_too_many_detections(self):
        with pytest.raises(ValidationError):
            TelemetryIngest(
                drone_id=uuid.uuid4(),
                timestamp=datetime.now(UTC),
                gps=GPSData(lat=25.0, lon=55.0, alt=50.0),
                battery_level=50.0,
                detections=[DetectionItem(type="person", confidence=0.5)] * 201,
            )

    def test_optional_fields(self):
        payload = TelemetryIngest(
            drone_id=uuid.uuid4(),
            timestamp=datetime.now(UTC),
            gps=GPSData(lat=0.0, lon=0.0, alt=0.0),
            battery_level=100.0,
        )
        assert payload.mission_id is None
        assert payload.velocity is None
        assert payload.heading is None
        assert payload.camera_frame_id is None
        assert payload.detections == []
