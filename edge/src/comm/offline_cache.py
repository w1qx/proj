"""Offline cache — SQLite queue for telemetry + alerts when backend is unreachable."""

from __future__ import annotations

import asyncio
import json
import logging
import time
from pathlib import Path

import aiosqlite

from src.config import OfflineConfig

logger = logging.getLogger(__name__)

CREATE_TABLE_SQL = """
CREATE TABLE IF NOT EXISTS offline_queue (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    payload_type TEXT NOT NULL,       -- 'telemetry' or 'alert'
    payload TEXT NOT NULL,            -- JSON string
    created_at REAL NOT NULL,
    attempts INTEGER DEFAULT 0,
    last_attempt REAL DEFAULT 0
);
"""


class OfflineCache:
    """
    SQLite-backed queue that persists data when the backend is unreachable.

    Data survives reboots. Background drainer periodically retries upload.
    """

    def __init__(self, config: OfflineConfig):
        self.cfg = config
        self._db_path = Path(config.db_path)
        self._db: aiosqlite.Connection | None = None
        self._drain_running = False

    async def init(self) -> None:
        """Initialize the SQLite database."""
        self._db_path.parent.mkdir(parents=True, exist_ok=True)
        self._db = await aiosqlite.connect(str(self._db_path))
        await self._db.execute(CREATE_TABLE_SQL)
        await self._db.commit()

        count = await self._count()
        if count > 0:
            logger.info("Offline cache loaded: %d pending items", count)

    async def enqueue(self, payload_type: str, payload: dict) -> None:
        """Add an item to the offline queue."""
        if not self._db:
            await self.init()

        await self._db.execute(
            "INSERT INTO offline_queue (payload_type, payload, created_at) VALUES (?, ?, ?)",
            (payload_type, json.dumps(payload), time.time()),
        )
        await self._db.commit()
        logger.debug("Queued offline %s", payload_type)

    async def dequeue(self, limit: int = 10) -> list[tuple[int, str, dict]]:
        """
        Get the oldest N items from the queue.

        Returns list of (id, payload_type, payload_dict).
        """
        if not self._db:
            return []

        cursor = await self._db.execute(
            "SELECT id, payload_type, payload FROM offline_queue "
            "ORDER BY created_at ASC LIMIT ?",
            (limit,),
        )
        rows = await cursor.fetchall()
        return [(row[0], row[1], json.loads(row[2])) for row in rows]

    async def mark_done(self, item_id: int) -> None:
        """Remove an item after successful upload."""
        if self._db:
            await self._db.execute("DELETE FROM offline_queue WHERE id = ?", (item_id,))
            await self._db.commit()

    async def mark_failed(self, item_id: int) -> None:
        """Increment attempt counter for a failed item."""
        if self._db:
            await self._db.execute(
                "UPDATE offline_queue SET attempts = attempts + 1, last_attempt = ? WHERE id = ?",
                (time.time(), item_id),
            )
            await self._db.commit()

    async def _count(self) -> int:
        if not self._db:
            return 0
        cursor = await self._db.execute("SELECT COUNT(*) FROM offline_queue")
        row = await cursor.fetchone()
        return row[0] if row else 0

    async def drain(self, upload_fn) -> int:
        """
        Attempt to upload queued items using the provided async upload function.

        upload_fn(payload_type, payload) → bool (success).
        Returns count of successfully uploaded items.
        """
        items = await self.dequeue(limit=self.cfg.max_size_mb)  # Use batch
        if not items:
            return 0

        uploaded = 0
        for item_id, payload_type, payload in items:
            try:
                success = await upload_fn(payload_type, payload)
                if success:
                    await self.mark_done(item_id)
                    uploaded += 1
                else:
                    await self.mark_failed(item_id)
            except Exception as e:
                logger.error("Drain failed for item %d: %s", item_id, e)
                await self.mark_failed(item_id)

        if uploaded > 0:
            logger.info("Drained %d/%d items from offline cache", uploaded, len(items))
        return uploaded

    async def start_drain_loop(self, upload_fn) -> None:
        """Background loop that periodically drains the queue."""
        self._drain_running = True
        while self._drain_running:
            try:
                await self.drain(upload_fn)
            except Exception as e:
                logger.error("Drain loop error: %s", e)
            await asyncio.sleep(self.cfg.drain_interval)

    def stop_drain(self) -> None:
        self._drain_running = False

    async def close(self) -> None:
        self._drain_running = False
        if self._db:
            await self._db.close()
            self._db = None

    @property
    def pending_count(self) -> int:
        """Sync approximate count (for health reporting)."""
        # For async-only usage, this is a rough estimate
        return 0  # Use _count() for accurate async count
