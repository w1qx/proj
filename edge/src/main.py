"""
Drone Edge AI — Main pipeline orchestrator.

CLI entry point that ties together:
  Camera → Detector → Tracker → Decision Engine → Communications → Streaming

Usage:
    python -m src.main --config config/default.yaml
    python -m src.main --config config/default.yaml --simulate video.mp4
"""

from __future__ import annotations

import argparse
import asyncio
import json
import logging
import logging.handlers
import signal
import sys
import time
from datetime import UTC, datetime
from pathlib import Path

import cv2
import numpy as np

from src.capture import CaptureEngine, Frame
from src.comm.client import BackendClient
from src.comm.offline_cache import OfflineCache
from src.comm.ws_client import AlertWSClient
from src.config import EdgeConfig, load_config
from src.decision_engine import DecisionEngine, ThreatEvent
from src.detector.base import Detection
from src.detector.factory import create_detector
from src.health_monitor import HealthMonitor
from src.stream.overlay import draw_detections, draw_hud
from src.stream.rtsp_server import RTSPServer
from src.tracker.byte_tracker import ByteTracker
from src.uploader import MediaUploader

logger = logging.getLogger("drone-edge")


def setup_logging(config: EdgeConfig) -> None:
    """Configure logging from config."""
    log_cfg = config.logging
    level = getattr(logging, log_cfg.level.upper(), logging.INFO)

    log_path = Path(log_cfg.file)
    log_path.parent.mkdir(parents=True, exist_ok=True)

    handlers: list[logging.Handler] = [logging.StreamHandler(sys.stdout)]

    file_handler = logging.handlers.RotatingFileHandler(
        log_path,
        maxBytes=log_cfg.max_size_mb * 1024 * 1024,
        backupCount=log_cfg.backup_count,
    )
    handlers.append(file_handler)

    if log_cfg.format == "json":
        fmt = logging.Formatter(
            '{"time":"%(asctime)s","level":"%(levelname)s","logger":"%(name)s","msg":"%(message)s"}'
        )
    else:
        fmt = logging.Formatter("%(asctime)s [%(levelname)s] %(name)s: %(message)s")

    logging.basicConfig(level=level, handlers=handlers)
    for h in handlers:
        h.setFormatter(fmt)


class Pipeline:
    """Main processing pipeline — orchestrates all subsystems."""

    def __init__(self, config: EdgeConfig):
        self.cfg = config
        self._running = False

        # Subsystems
        self.capture = CaptureEngine(config.camera)
        self.detector = None  # Lazy-init
        self.tracker = ByteTracker(config.tracker) if config.tracker.enabled else None
        self.decision_engine = DecisionEngine(config.rules)
        self.backend_client = BackendClient(config.backend)
        self.ws_client = AlertWSClient(config.backend)
        self.offline_cache = OfflineCache(config.offline)
        self.rtsp_server = RTSPServer(config.stream)
        self.uploader = MediaUploader(config.media)
        self.health_monitor = HealthMonitor(config.health)

        # State
        self._frame_count = 0
        self._last_telemetry_time = 0.0
        self._telemetry_batch: list[dict] = []

    async def start(self) -> None:
        """Initialize and run the full pipeline."""
        logger.info("═══ Drone Edge AI starting ═══")
        logger.info("Drone: %s (%s)", self.cfg.drone.name, self.cfg.drone.id)

        # Initialize detector
        try:
            self.detector = create_detector(self.cfg.detector)
        except Exception as e:
            logger.error("Detector init failed: %s", e)
            raise

        # Initialize offline cache
        await self.offline_cache.init()

        # Start camera
        self.capture.start()

        # Start RTSP stream
        self.rtsp_server.start(self.cfg.camera.width, self.cfg.camera.height, self.cfg.camera.fps)

        # Setup health monitor callbacks
        self.health_monitor.set_callbacks(
            on_throttle=self._on_thermal_throttle,
            on_battery_alert=self._on_battery_alert,
        )

        # Run concurrent tasks
        self._running = True
        await asyncio.gather(
            self._main_loop(),
            self.health_monitor.start(),
            self._telemetry_sender(),
            self.offline_cache.start_drain_loop(self._drain_upload_fn),
            self.uploader.upload_loop(self.backend_client.upload_media),
            return_exceptions=True,
        )

    async def _main_loop(self) -> None:
        """Core frame-processing loop."""
        logger.info("Pipeline running — press Ctrl+C to stop")

        while self._running:
            frame = self.capture.read()
            if frame is None:
                await asyncio.sleep(0.01)
                continue

            self._frame_count += 1
            t0 = time.monotonic()

            # ── Detect ──
            detections = self.detector.detect(frame.image)

            # ── Track ──
            tracks = []
            if self.tracker and detections:
                tracks = self.tracker.update(detections)

            # ── Decision engine ──
            telemetry_data = self._build_telemetry(frame, detections, tracks)
            threats = self.decision_engine.evaluate(detections, tracks, telemetry_data)

            # ── Handle threats ──
            for threat in threats:
                await self._handle_threat(threat, frame, detections, tracks)

            # ── Overlay + stream ──
            if self.rtsp_server.is_running:
                annotated = draw_detections(
                    frame.image, detections, tracks, threats,
                    self.cfg.stream.overlay,
                )
                annotated = draw_hud(
                    annotated,
                    self.capture.fps,
                    self.health_monitor.metrics.battery_level,
                    len(detections),
                    len(tracks),
                )
                self.rtsp_server.push_frame(annotated)

            # ── Batch telemetry ──
            self._telemetry_batch.append(telemetry_data)

            # Periodic logging
            if self._frame_count % 100 == 0:
                elapsed = time.monotonic() - t0
                logger.info(
                    "Frame %d | FPS: %.1f | Detections: %d | Tracks: %d | Proc: %.1fms",
                    self._frame_count, self.capture.fps,
                    len(detections), len(tracks), elapsed * 1000,
                )

            # Yield to event loop
            await asyncio.sleep(0)

    async def _telemetry_sender(self) -> None:
        """Periodically send batched telemetry to backend."""
        while self._running:
            await asyncio.sleep(self.cfg.backend.telemetry_interval)

            if not self._telemetry_batch:
                continue

            batch = self._telemetry_batch[:self.cfg.backend.batch_size]
            self._telemetry_batch = self._telemetry_batch[self.cfg.backend.batch_size:]

            # Try to send
            if len(batch) == 1:
                result = await self.backend_client.post_telemetry(batch[0])
            else:
                result = await self.backend_client.post_telemetry_batch(batch)

            # If failed, cache offline
            if result is None:
                for item in batch:
                    await self.offline_cache.enqueue("telemetry", item)

    async def _handle_threat(self, threat: ThreatEvent, frame: Frame,
                             detections: list[Detection], tracks: list) -> None:
        """Process a threat event: alert, snapshot, upload."""
        logger.warning("THREAT: [%s] %s — %s", threat.severity, threat.rule_type, threat.title)

        # Build alert payload matching backend schema
        alert_payload = {
            "drone_id": self.cfg.drone.id,
            "rule_type": threat.rule_type,
            "severity": threat.severity,
            "title": threat.title,
            "description": threat.description,
            "evidence": threat.evidence,
            "timestamp": datetime.now(UTC).isoformat(),
            "gps": {
                "lat": self.cfg.gps.mock_lat,
                "lon": self.cfg.gps.mock_lon,
                "alt": self.cfg.gps.mock_alt,
            },
        }

        # Try WebSocket first, fall back to REST, then offline cache
        sent = False
        if self.ws_client.is_connected:
            sent = await self.ws_client.send_alert(alert_payload)

        if not sent:
            result = await self.backend_client.post_telemetry(alert_payload)
            if result is None:
                await self.offline_cache.enqueue("alert", alert_payload)

        # Save evidence snapshot
        if self.cfg.media.upload_on_alert:
            snapshot_path = self.uploader.save_snapshot(frame.image, tag=threat.rule_type)
            await self.uploader.queue_upload(snapshot_path)

            # Save short clip from ring buffer
            recent_frames = self.capture.replay(self.cfg.media.clip_fps * self.cfg.media.clip_duration)
            if recent_frames:
                clip_path = self.uploader.save_clip(
                    [f.image for f in recent_frames], tag=threat.rule_type,
                )
                if clip_path:
                    await self.uploader.queue_upload(clip_path)

    def _build_telemetry(self, frame: Frame, detections: list[Detection],
                         tracks: list) -> dict:
        """Build a telemetry payload matching the backend schema."""
        return {
            "drone_id": self.cfg.drone.id,
            "timestamp": datetime.now(UTC).isoformat(),
            "gps": {
                "lat": self.cfg.gps.mock_lat,
                "lon": self.cfg.gps.mock_lon,
                "alt": self.cfg.gps.mock_alt,
            },
            "battery_level": self.health_monitor.metrics.battery_level,
            "velocity": 0.0,
            "heading": 0.0,
            "detections": [
                {
                    "type": t.class_name,
                    "confidence": round(t.confidence, 3),
                    "bbox": {
                        "x": int(t.bbox[0]), "y": int(t.bbox[1]),
                        "w": int(t.bbox[2] - t.bbox[0]),
                        "h": int(t.bbox[3] - t.bbox[1]),
                    },
                    "extra_meta": {"tracking_id": str(t.track_id)},
                }
                for t in tracks
            ] if self.tracker else [
                {
                    "type": d.class_name,
                    "confidence": round(d.confidence, 3),
                    "bbox": {
                        "x": int(d.bbox[0]), "y": int(d.bbox[1]),
                        "w": int(d.bbox[2] - d.bbox[0]), "h": int(d.bbox[3] - d.bbox[1]),
                    },
                }
                for d in detections
            ],
        }

    async def _drain_upload_fn(self, payload_type: str, payload: dict) -> bool:
        """Upload function for offline cache drain."""
        if payload_type == "telemetry":
            result = await self.backend_client.post_telemetry(payload)
        else:
            result = await self.backend_client.post_telemetry(payload)
        return result is not None

    def _on_thermal_throttle(self, target_fps: int) -> None:
        """Callback from health monitor for thermal throttling."""
        self.capture.set_fps(target_fps)

    def _on_battery_alert(self, level: float, critical: bool) -> None:
        """Callback from health monitor for battery alerts."""
        if critical:
            logger.critical("BATTERY CRITICAL: %.1f%% — initiating return-to-home", level)
            # MAVLink RTL command would go here if flight controller is connected

    async def stop(self) -> None:
        """Gracefully shut down all subsystems."""
        logger.info("Shutting down pipeline...")
        self._running = False
        self.capture.stop()
        self.rtsp_server.stop()
        self.health_monitor.stop()
        self.offline_cache.stop_drain()
        await self.offline_cache.close()
        await self.backend_client.close()
        await self.ws_client.close()
        logger.info("Pipeline stopped")


def main():
    """CLI entry point."""
    parser = argparse.ArgumentParser(
        description="Drone Edge AI — Raspberry Pi security processing pipeline",
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    parser.add_argument(
        "--config", "-c",
        default="config/default.yaml",
        help="Path to YAML config file (default: config/default.yaml)",
    )
    parser.add_argument(
        "--simulate", "-s",
        default=None,
        help="Path to video file for simulation mode (overrides config)",
    )
    parser.add_argument(
        "--log-level",
        choices=["DEBUG", "INFO", "WARNING", "ERROR"],
        default=None,
        help="Override log level",
    )
    args = parser.parse_args()

    # Load config
    config = load_config(args.config)

    # CLI overrides
    if args.simulate:
        config.camera.simulate = args.simulate
    if args.log_level:
        config.logging.level = args.log_level

    # Setup logging
    setup_logging(config)

    # Create and run pipeline
    pipeline = Pipeline(config)

    # Graceful shutdown
    loop = asyncio.new_event_loop()

    def shutdown_handler(sig, _frame):
        logger.info("Signal %s received", sig)
        loop.create_task(pipeline.stop())

    signal.signal(signal.SIGINT, shutdown_handler)
    signal.signal(signal.SIGTERM, shutdown_handler)

    try:
        loop.run_until_complete(pipeline.start())
    except KeyboardInterrupt:
        loop.run_until_complete(pipeline.stop())
    finally:
        loop.close()
        logger.info("Drone Edge AI stopped")


if __name__ == "__main__":
    main()
