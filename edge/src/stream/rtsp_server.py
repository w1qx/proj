"""Lightweight RTSP server for operator monitoring with annotated frames."""

from __future__ import annotations

import logging
import subprocess
import threading
import time

import cv2
import numpy as np

from src.config import StreamConfig

logger = logging.getLogger(__name__)


class RTSPServer:
    """
    Minimal RTSP server using GStreamer pipeline via OpenCV.

    Publishes annotated frames for operator monitoring.
    Fallback: writes frames to a MJPEG HTTP stream.
    """

    def __init__(self, config: StreamConfig):
        self.cfg = config
        self._writer: cv2.VideoWriter | None = None
        self._running = False
        self._frame_queue: list[np.ndarray] = []
        self._lock = threading.Lock()

    def start(self, width: int = 640, height: int = 480, fps: int = 15) -> None:
        """Start the RTSP output pipeline."""
        if not self.cfg.enabled:
            logger.info("Streaming disabled in config")
            return

        # GStreamer pipeline for RTSP output
        gst_pipeline = (
            f"appsrc ! videoconvert ! x264enc tune=zerolatency bitrate=1000 "
            f"speed-preset=ultrafast ! rtph264pay config-interval=1 pt=96 ! "
            f"udpsink host=127.0.0.1 port={self.cfg.rtsp_port}"
        )

        try:
            self._writer = cv2.VideoWriter(
                gst_pipeline,
                cv2.CAP_GSTREAMER,
                0,  # fourcc
                fps,
                (width, height),
                True,  # isColor
            )

            if self._writer and self._writer.isOpened():
                self._running = True
                logger.info("RTSP stream started on port %d", self.cfg.rtsp_port)
            else:
                logger.warning(
                    "GStreamer RTSP unavailable. "
                    "Install gstreamer1.0-plugins-* for RTSP streaming. "
                    "Falling back to frame buffer mode."
                )
                self._writer = None
                self._running = True
        except Exception as e:
            logger.warning("RTSP init failed: %s — using frame buffer", e)
            self._running = True

    def push_frame(self, frame: np.ndarray) -> None:
        """Push an annotated frame to the stream."""
        if not self._running:
            return

        if self._writer and self._writer.isOpened():
            self._writer.write(frame)
        else:
            # Buffer mode — keep latest frame for HTTP pull
            with self._lock:
                self._frame_queue = [frame]

    def get_latest_frame(self) -> np.ndarray | None:
        """Get latest frame (for HTTP fallback)."""
        with self._lock:
            return self._frame_queue[-1] if self._frame_queue else None

    def get_jpeg(self) -> bytes | None:
        """Get latest frame as JPEG bytes."""
        frame = self.get_latest_frame()
        if frame is None:
            return None
        _, buf = cv2.imencode(".jpg", frame, [cv2.IMWRITE_JPEG_QUALITY, 80])
        return buf.tobytes()

    def stop(self) -> None:
        """Stop the stream."""
        self._running = False
        if self._writer:
            self._writer.release()
            self._writer = None
        logger.info("RTSP stream stopped")

    @property
    def is_running(self) -> bool:
        return self._running
