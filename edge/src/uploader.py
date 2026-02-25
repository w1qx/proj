"""Media uploader — snapshots, clips, and S3 upload via backend signed URLs."""

from __future__ import annotations

import asyncio
import logging
import os
import time
from pathlib import Path

import cv2
import numpy as np

from src.config import MediaConfig

logger = logging.getLogger(__name__)


class MediaUploader:
    """
    Manages local media cache (snapshots + clips) and background upload.

    - Saves key-frame snapshots on alerts.
    - Records short video clips around threat events.
    - Uploads to backend via /api/v1/media/upload.
    - LRU eviction when cache exceeds max size.
    """

    def __init__(self, config: MediaConfig):
        self.cfg = config
        self._snapshot_dir = Path(config.snapshot_dir)
        self._clip_dir = Path(config.clip_dir)
        self._snapshot_dir.mkdir(parents=True, exist_ok=True)
        self._clip_dir.mkdir(parents=True, exist_ok=True)
        self._upload_queue: asyncio.Queue = asyncio.Queue()

    def save_snapshot(self, frame: np.ndarray, tag: str = "") -> str:
        """Save a key-frame JPEG to disk. Returns the file path."""
        ts = int(time.time() * 1000)
        filename = f"snap_{ts}_{tag}.jpg"
        path = self._snapshot_dir / filename
        cv2.imwrite(str(path), frame, [cv2.IMWRITE_JPEG_QUALITY, 90])
        logger.debug("Snapshot saved: %s", path)
        self._evict_if_needed()
        return str(path)

    def save_clip(self, frames: list[np.ndarray], tag: str = "") -> str:
        """Save a short video clip from frames. Returns the file path."""
        if not frames:
            return ""

        ts = int(time.time() * 1000)
        filename = f"clip_{ts}_{tag}.mp4"
        path = self._clip_dir / filename

        h, w = frames[0].shape[:2]
        fourcc = cv2.VideoWriter_fourcc(*"mp4v")
        writer = cv2.VideoWriter(str(path), fourcc, self.cfg.clip_fps, (w, h))

        for frame in frames:
            writer.write(frame)
        writer.release()

        logger.debug("Clip saved: %s (%d frames)", path, len(frames))
        self._evict_if_needed()
        return str(path)

    async def queue_upload(self, file_path: str) -> None:
        """Add a file to the async upload queue."""
        await self._upload_queue.put(file_path)

    async def upload_loop(self, upload_fn) -> None:
        """
        Background loop that uploads queued files.

        upload_fn(file_path: str) → dict | None
        """
        while True:
            file_path = await self._upload_queue.get()
            try:
                result = await upload_fn(file_path)
                if result:
                    logger.info("Uploaded: %s → %s", file_path, result.get("key", "unknown"))
                    # Optionally delete local file after upload
                else:
                    logger.warning("Upload failed, re-queuing: %s", file_path)
                    await self._upload_queue.put(file_path)
                    await asyncio.sleep(5)
            except Exception as e:
                logger.error("Upload error: %s — %s", file_path, e)
                await asyncio.sleep(5)

    def _evict_if_needed(self) -> None:
        """Remove oldest files if cache exceeds max size."""
        total_mb = self._dir_size_mb(self._snapshot_dir) + self._dir_size_mb(self._clip_dir)
        if total_mb <= self.cfg.max_cache_mb:
            return

        # Evict oldest snapshots first, then clips
        for directory in [self._snapshot_dir, self._clip_dir]:
            files = sorted(directory.iterdir(), key=lambda f: f.stat().st_mtime)
            for f in files:
                if total_mb <= self.cfg.max_cache_mb * 0.8:
                    break
                size_mb = f.stat().st_size / (1024 * 1024)
                f.unlink()
                total_mb -= size_mb
                logger.debug("Evicted: %s (%.1f MB)", f.name, size_mb)

    @staticmethod
    def _dir_size_mb(directory: Path) -> float:
        return sum(f.stat().st_size for f in directory.iterdir() if f.is_file()) / (1024 * 1024)
