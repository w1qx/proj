"""Camera capture pipeline — V4L2 + ring buffer + simulator mode."""

from __future__ import annotations

import logging
import time
from collections import deque
from dataclasses import dataclass, field
from pathlib import Path
from threading import Event, Thread

import cv2
import numpy as np

from src.config import CameraConfig

logger = logging.getLogger(__name__)


@dataclass
class Frame:
    """Captured frame with metadata."""
    image: np.ndarray
    timestamp: float              # time.time()
    frame_id: int
    width: int
    height: int


class CaptureEngine:
    """
    Camera capture with V4L2 backend, ring buffer, and optional simulator mode.

    Usage:
        cap = CaptureEngine(config)
        cap.start()
        frame = cap.read()      # latest frame
        frames = cap.replay(n)  # last N frames
        cap.stop()
    """

    def __init__(self, config: CameraConfig):
        self._cfg = config
        self._cap: cv2.VideoCapture | None = None
        self._buffer: deque[Frame] = deque(maxlen=config.buffer_size)
        self._frame_id = 0
        self._running = Event()
        self._thread: Thread | None = None
        self._latest: Frame | None = None
        self._target_fps = config.fps
        self._actual_fps = 0.0

    def start(self) -> None:
        """Open camera and start capture thread."""
        if self._cfg.simulate:
            video_path = Path(self._cfg.simulate)
            if not video_path.exists():
                raise FileNotFoundError(f"Simulation video not found: {video_path}")
            self._cap = cv2.VideoCapture(str(video_path))
            logger.info("Simulator mode: %s", video_path)
        else:
            # Use V4L2 backend for low latency on Linux
            self._cap = cv2.VideoCapture(self._cfg.device, cv2.CAP_V4L2)
            self._cap.set(cv2.CAP_PROP_FRAME_WIDTH, self._cfg.width)
            self._cap.set(cv2.CAP_PROP_FRAME_HEIGHT, self._cfg.height)
            self._cap.set(cv2.CAP_PROP_FPS, self._cfg.fps)

            # Set MJPG for faster capture
            if self._cfg.format == "MJPG":
                fourcc = cv2.VideoWriter_fourcc(*"MJPG")
                self._cap.set(cv2.CAP_PROP_FOURCC, fourcc)

            logger.info(
                "Camera opened: %s (%dx%d @ %d fps)",
                self._cfg.device,
                self._cfg.width,
                self._cfg.height,
                self._cfg.fps,
            )

        if not self._cap.isOpened():
            raise RuntimeError(f"Failed to open camera: {self._cfg.device}")

        self._running.set()
        self._thread = Thread(target=self._capture_loop, daemon=True, name="capture")
        self._thread.start()

    def _capture_loop(self) -> None:
        """Background capture loop — runs in dedicated thread."""
        frame_interval = 1.0 / self._target_fps
        fps_window: deque[float] = deque(maxlen=30)

        while self._running.is_set():
            t0 = time.monotonic()
            ret, raw = self._cap.read()

            if not ret:
                if self._cfg.simulate:
                    # Loop video in simulator mode
                    self._cap.set(cv2.CAP_PROP_POS_FRAMES, 0)
                    continue
                logger.warning("Camera read failed, retrying...")
                time.sleep(0.1)
                continue

            self._frame_id += 1
            frame = Frame(
                image=raw,
                timestamp=time.time(),
                frame_id=self._frame_id,
                width=raw.shape[1],
                height=raw.shape[0],
            )

            self._latest = frame
            self._buffer.append(frame)

            # FPS tracking
            elapsed = time.monotonic() - t0
            fps_window.append(elapsed)
            if len(fps_window) >= 30:
                self._actual_fps = len(fps_window) / sum(fps_window)

            # Rate limiting
            sleep_time = frame_interval - elapsed
            if sleep_time > 0:
                time.sleep(sleep_time)

    def read(self) -> Frame | None:
        """Get the latest captured frame (non-blocking)."""
        return self._latest

    def replay(self, n: int = 10) -> list[Frame]:
        """Get the last N frames from the ring buffer."""
        frames = list(self._buffer)
        return frames[-n:]

    def preprocess(self, frame: Frame, target_size: tuple[int, int]) -> np.ndarray:
        """Resize and normalize frame for model input."""
        img = cv2.resize(frame.image, target_size)
        img = cv2.cvtColor(img, cv2.COLOR_BGR2RGB)
        img = img.astype(np.float32) / 255.0
        # CHW layout for typical model input
        img = np.transpose(img, (2, 0, 1))
        return np.expand_dims(img, axis=0)  # Add batch dimension

    @property
    def fps(self) -> float:
        return self._actual_fps

    @property
    def is_running(self) -> bool:
        return self._running.is_set()

    def set_fps(self, fps: int) -> None:
        """Dynamically adjust target FPS (for thermal throttling)."""
        self._target_fps = max(1, fps)

    def stop(self) -> None:
        """Stop capture and release camera."""
        self._running.clear()
        if self._thread and self._thread.is_alive():
            self._thread.join(timeout=3.0)
        if self._cap:
            self._cap.release()
            self._cap = None
        logger.info("Capture stopped")
