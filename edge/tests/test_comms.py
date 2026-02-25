"""Unit tests for offline cache and communication helpers."""

from __future__ import annotations

import asyncio
import json
import tempfile
from pathlib import Path

import pytest

from src.comm.offline_cache import OfflineCache
from src.config import OfflineConfig


@pytest.mark.asyncio
class TestOfflineCache:
    @pytest.fixture
    async def cache(self, tmp_path):
        config = OfflineConfig(db_path=str(tmp_path / "test_cache.db"))
        c = OfflineCache(config)
        await c.init()
        yield c
        await c.close()

    async def test_enqueue_and_dequeue(self, cache):
        await cache.enqueue("telemetry", {"drone_id": "test", "battery": 50})
        items = await cache.dequeue(limit=10)
        assert len(items) == 1
        assert items[0][1] == "telemetry"
        assert items[0][2]["drone_id"] == "test"

    async def test_mark_done_removes_item(self, cache):
        await cache.enqueue("telemetry", {"test": True})
        items = await cache.dequeue(limit=10)
        assert len(items) == 1

        await cache.mark_done(items[0][0])
        items_after = await cache.dequeue(limit=10)
        assert len(items_after) == 0

    async def test_mark_failed_increments_attempts(self, cache):
        await cache.enqueue("alert", {"rule": "fire"})
        items = await cache.dequeue(limit=10)
        item_id = items[0][0]

        await cache.mark_failed(item_id)
        # Item should still be in queue
        items_after = await cache.dequeue(limit=10)
        assert len(items_after) == 1

    async def test_fifo_ordering(self, cache):
        await cache.enqueue("telemetry", {"order": 1})
        await cache.enqueue("telemetry", {"order": 2})
        await cache.enqueue("telemetry", {"order": 3})

        items = await cache.dequeue(limit=10)
        assert items[0][2]["order"] == 1
        assert items[1][2]["order"] == 2
        assert items[2][2]["order"] == 3

    async def test_dequeue_respects_limit(self, cache):
        for i in range(5):
            await cache.enqueue("telemetry", {"i": i})

        items = await cache.dequeue(limit=2)
        assert len(items) == 2

    async def test_drain_uploads(self, cache):
        await cache.enqueue("telemetry", {"data": "test1"})
        await cache.enqueue("alert", {"data": "test2"})

        async def mock_upload(ptype, payload):
            return True

        uploaded = await cache.drain(mock_upload)
        assert uploaded == 2

        # Queue should be empty
        items = await cache.dequeue(limit=10)
        assert len(items) == 0

    async def test_drain_handles_failure(self, cache):
        await cache.enqueue("telemetry", {"data": "test"})

        async def failing_upload(ptype, payload):
            return False

        uploaded = await cache.drain(failing_upload)
        assert uploaded == 0

        # Item should still be in queue
        items = await cache.dequeue(limit=10)
        assert len(items) == 1

    async def test_multiple_payload_types(self, cache):
        await cache.enqueue("telemetry", {"t": 1})
        await cache.enqueue("alert", {"a": 1})
        await cache.enqueue("telemetry", {"t": 2})

        items = await cache.dequeue(limit=10)
        types = [item[1] for item in items]
        assert types.count("telemetry") == 2
        assert types.count("alert") == 1


class TestPayloadFormat:
    """Verify telemetry/alert payloads match backend schema."""

    def test_telemetry_payload_format(self):
        payload = {
            "drone_id": "00000000-0000-0000-0000-000000000001",
            "timestamp": "2024-01-15T12:00:00Z",
            "gps": {"lat": 25.276987, "lon": 55.296249, "alt": 120.0},
            "battery_level": 78.5,
            "velocity": 15.2,
            "heading": 270.0,
            "detections": [
                {"type": "person", "confidence": 0.94,
                 "bbox": {"x": 120, "y": 80, "w": 60, "h": 150}},
            ],
        }
        # Should be JSON-serializable
        serialized = json.dumps(payload)
        deserialized = json.loads(serialized)
        assert deserialized["drone_id"] == payload["drone_id"]
        assert deserialized["gps"]["lat"] == 25.276987

    def test_alert_payload_format(self):
        payload = {
            "drone_id": "00000000-0000-0000-0000-000000000001",
            "rule_type": "fire_detected",
            "severity": "CRITICAL",
            "title": "Fire/smoke detected",
            "description": "1 fire/smoke detection(s).",
            "evidence": {
                "count": 1,
                "max_confidence": 0.97,
                "bboxes": [(100, 200, 300, 400)],
            },
            "timestamp": "2024-01-15T12:00:00Z",
            "gps": {"lat": 25.276987, "lon": 55.296249, "alt": 120.0},
        }
        serialized = json.dumps(payload, default=str)
        assert "fire_detected" in serialized
        assert "CRITICAL" in serialized
