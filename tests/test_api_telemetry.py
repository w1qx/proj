"""Integration tests for the telemetry API endpoint."""

from __future__ import annotations

import uuid
from datetime import UTC, datetime

import pytest
from httpx import AsyncClient

from app.core.security import hash_password
from app.models.drone import Drone
from app.models.user import User, UserRole


@pytest.mark.asyncio
class TestTelemetryIngestion:
    async def test_ingest_telemetry_success(self, client: AsyncClient, auth_headers, db_session):
        # Create a drone first
        drone = Drone(
            id=uuid.uuid4(),
            name="Test Drone",
            serial_number="SN-001",
        )
        db_session.add(drone)
        await db_session.commit()

        payload = {
            "drone_id": str(drone.id),
            "timestamp": datetime.now(UTC).isoformat(),
            "gps": {"lat": 25.276, "lon": 55.296, "alt": 100.0},
            "battery_level": 85.0,
            "velocity": 12.5,
            "heading": 180.0,
            "detections": [
                {"type": "person", "confidence": 0.92, "bbox": {"x": 10, "y": 20, "w": 50, "h": 100}},
                {"type": "vehicle", "confidence": 0.87},
            ],
        }

        response = await client.post("/api/v1/drone/telemetry", json=payload, headers=auth_headers)
        assert response.status_code == 201
        data = response.json()
        assert data["drone_id"] == str(drone.id)
        assert data["battery_level"] == 85.0
        assert data["detection_count"] == 2

    async def test_ingest_telemetry_unauthenticated(self, client: AsyncClient):
        payload = {
            "drone_id": str(uuid.uuid4()),
            "timestamp": datetime.now(UTC).isoformat(),
            "gps": {"lat": 25.0, "lon": 55.0, "alt": 50.0},
            "battery_level": 50.0,
        }
        response = await client.post("/api/v1/drone/telemetry", json=payload)
        assert response.status_code in (401, 403)

    async def test_ingest_telemetry_invalid_gps(self, client: AsyncClient, auth_headers):
        payload = {
            "drone_id": str(uuid.uuid4()),
            "timestamp": datetime.now(UTC).isoformat(),
            "gps": {"lat": 999.0, "lon": 55.0, "alt": 50.0},
            "battery_level": 50.0,
        }
        response = await client.post("/api/v1/drone/telemetry", json=payload, headers=auth_headers)
        assert response.status_code == 422


@pytest.mark.asyncio
class TestHealthEndpoints:
    async def test_health(self, client: AsyncClient):
        response = await client.get("/health")
        assert response.status_code == 200
        assert response.json()["status"] == "ok"
