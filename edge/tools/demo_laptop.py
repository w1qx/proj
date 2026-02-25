#!/usr/bin/env python3
"""
demo_laptop.py — Run the drone AI pipeline on your laptop with a live OpenCV window.

This is a standalone laptop demo that:
  1. Opens the webcam (or a video file)
  2. Runs YOLOv8n detection via ONNX Runtime
  3. Runs ByteTrack tracking
  4. Evaluates threat rules
  5. Shows live annotated video in an OpenCV window
  6. Logs detections and tracks to console
  7. Optionally sends telemetry to the backend

No Raspberry Pi, GStreamer, or accelerator needed.

Usage:
    python tools/demo_laptop.py                           # Webcam
    python tools/demo_laptop.py --video tests/sample.mp4  # Video file
    python tools/demo_laptop.py --no-backend              # Skip backend comms
    python tools/demo_laptop.py --record output.mp4       # Record session
"""

from __future__ import annotations

import argparse
import asyncio
import logging
import sys
import time
from collections import deque
from pathlib import Path

# Add project root to path
sys.path.insert(0, str(Path(__file__).parent.parent))

import cv2
import numpy as np

from src.config import load_config
from src.decision_engine import DecisionEngine, ThreatEvent
from src.detector.base import Detection
from src.detector.factory import create_detector
from src.stream.overlay import draw_detections, draw_hud
from src.tracker.byte_tracker import ByteTracker

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)
logger = logging.getLogger("demo")

# ── Color scheme for the terminal ─────────────────────────
SEVERITY_EMOJI = {
    "LOW": "🟢",
    "MEDIUM": "🟡",
    "HIGH": "🟠",
    "CRITICAL": "🔴",
    "OPERATIONAL": "🔵",
}


class LaptopDemo:
    """Live laptop demo with OpenCV window."""

    def __init__(self, config_path: str, video_path: str = None,
                 record_path: str = None, no_backend: bool = True):
        self.config = load_config(config_path)

        # Override for laptop
        if video_path:
            self.config.camera.simulate = video_path

        self.record_path = record_path
        self.no_backend = no_backend

        # Subsystems
        self.detector = None
        self.tracker = None
        self.decision_engine = DecisionEngine(self.config.rules)

        # Stats
        self._frame_count = 0
        self._fps_times: deque = deque(maxlen=60)
        self._total_detections = 0
        self._total_tracks = 0
        self._total_threats = 0

    def run(self) -> None:
        """Main demo loop with OpenCV window."""
        logger.info("═══════════════════════════════════════════")
        logger.info("  🚁 Drone Edge AI — Laptop Demo")
        logger.info("═══════════════════════════════════════════")
        logger.info("Config: %s", self.config.drone.name)

        # Load detector
        logger.info("Loading detector: %s → %s",
                     self.config.detector.backend, self.config.detector.model_path)
        try:
            self.detector = create_detector(self.config.detector)
        except Exception as e:
            logger.error("Failed to load model: %s", e)
            logger.error("Run: python tools/download_model.py")
            return

        # Init tracker
        if self.config.tracker.enabled:
            self.tracker = ByteTracker(self.config.tracker)

        # Open camera
        source = self.config.camera.simulate or int(self.config.camera.device)
        cap = cv2.VideoCapture(source)

        if not cap.isOpened():
            logger.error("Cannot open camera/video: %s", source)
            if isinstance(source, int):
                logger.error("Tip: Try --video <path> to use a video file instead")
            return

        cap.set(cv2.CAP_PROP_FRAME_WIDTH, self.config.camera.width)
        cap.set(cv2.CAP_PROP_FRAME_HEIGHT, self.config.camera.height)

        actual_w = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
        actual_h = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
        logger.info("Camera opened: %dx%d", actual_w, actual_h)

        # Video recorder
        recorder = None
        if self.record_path:
            fourcc = cv2.VideoWriter_fourcc(*"mp4v")
            recorder = cv2.VideoWriter(self.record_path, fourcc, 15, (actual_w, actual_h))
            logger.info("Recording to: %s", self.record_path)

        # Create window
        window_name = f"Drone AI - {self.config.drone.name}"
        cv2.namedWindow(window_name, cv2.WINDOW_NORMAL)
        cv2.resizeWindow(window_name, 960, 720)

        logger.info("─────────────────────────────────────────")
        logger.info("  Press 'q' or ESC to quit")
        logger.info("  Press 's' to save snapshot")
        logger.info("  Press 'r' to reset tracker")
        logger.info("  Press 't' to toggle threat rules")
        logger.info("─────────────────────────────────────────")

        rules_enabled = True
        mock_battery = 85.0  # Simulated battery

        try:
            while True:
                t0 = time.monotonic()

                ret, frame = cap.read()
                if not ret:
                    if self.config.camera.simulate:
                        cap.set(cv2.CAP_PROP_POS_FRAMES, 0)
                        continue
                    break

                self._frame_count += 1

                # ── Detect ──
                detections = self.detector.detect(frame)
                self._total_detections += len(detections)

                # ── Track ──
                tracks = []
                if self.tracker and detections:
                    tracks = self.tracker.update(detections)
                    self._total_tracks += len(tracks)

                # ── Decision engine ──
                threats = []
                if rules_enabled:
                    telemetry = {
                        "battery_level": mock_battery,
                        "lat": self.config.gps.mock_lat,
                        "lon": self.config.gps.mock_lon,
                        "timestamp": time.time(),
                    }
                    threats = self.decision_engine.evaluate(detections, tracks, telemetry)
                    self._total_threats += len(threats)

                    for t in threats:
                        emoji = SEVERITY_EMOJI.get(t.severity, "⚪")
                        logger.warning(
                            "%s THREAT [%s]: %s — %s",
                            emoji, t.severity, t.rule_type, t.title,
                        )

                # ── Annotate frame ──
                annotated = draw_detections(
                    frame, detections, tracks, threats,
                    self.config.stream.overlay,
                )

                # FPS calculation
                elapsed = time.monotonic() - t0
                self._fps_times.append(elapsed)
                fps = len(self._fps_times) / sum(self._fps_times)

                annotated = draw_hud(annotated, fps, mock_battery,
                                     len(detections), len(tracks))

                # Demo info bar at bottom
                self._draw_info_bar(annotated, fps, len(detections), len(tracks),
                                    rules_enabled, mock_battery)

                # Record if enabled
                if recorder:
                    recorder.write(annotated)

                # Show
                cv2.imshow(window_name, annotated)

                # Keyboard input
                key = cv2.waitKey(1) & 0xFF
                if key == ord("q") or key == 27:  # q or ESC
                    break
                elif key == ord("s"):
                    snap_path = f"data/snapshots/demo_snap_{int(time.time())}.jpg"
                    Path("data/snapshots").mkdir(parents=True, exist_ok=True)
                    cv2.imwrite(snap_path, annotated)
                    logger.info("📸 Snapshot saved: %s", snap_path)
                elif key == ord("r"):
                    if self.tracker:
                        self.tracker.reset()
                        logger.info("🔄 Tracker reset")
                elif key == ord("t"):
                    rules_enabled = not rules_enabled
                    logger.info("🚨 Threat rules: %s",
                                "ENABLED" if rules_enabled else "DISABLED")

                # Simulate battery drain
                mock_battery = max(0, mock_battery - 0.001)

                # Periodic stats
                if self._frame_count % 150 == 0:
                    logger.info(
                        "📊 Frame %d | FPS: %.1f | Detections: %d total | "
                        "Tracks: %d total | Threats: %d total",
                        self._frame_count, fps,
                        self._total_detections,
                        self._total_tracks,
                        self._total_threats,
                    )

        except KeyboardInterrupt:
            logger.info("Interrupted by user")
        finally:
            cap.release()
            if recorder:
                recorder.release()
            cv2.destroyAllWindows()

            self._print_summary()

    def _draw_info_bar(self, frame: np.ndarray, fps: float,
                       det_count: int, track_count: int,
                       rules_on: bool, battery: float) -> None:
        """Draw a status bar at the bottom of the frame."""
        h, w = frame.shape[:2]
        bar_h = 35
        cv2.rectangle(frame, (0, h - bar_h), (w, h), (40, 40, 40), -1)

        text_parts = [
            f"FPS:{fps:.0f}",
            f"Det:{det_count}",
            f"Trk:{track_count}",
            f"Rules:{'ON' if rules_on else 'OFF'}",
            f"Bat:{battery:.0f}%",
            "Press Q to quit | S=snap | R=reset | T=toggle rules",
        ]
        text = "  │  ".join(text_parts)

        cv2.putText(
            frame, text, (10, h - 10),
            cv2.FONT_HERSHEY_SIMPLEX, 0.4, (200, 200, 200), 1, cv2.LINE_AA,
        )

    def _print_summary(self) -> None:
        """Print session summary."""
        logger.info("═══════════════════════════════════════════")
        logger.info("  📝 Demo Session Summary")
        logger.info("═══════════════════════════════════════════")
        logger.info("  Frames processed: %d", self._frame_count)
        logger.info("  Total detections: %d", self._total_detections)
        logger.info("  Total tracks:     %d", self._total_tracks)
        logger.info("  Total threats:    %d", self._total_threats)
        if self._fps_times:
            avg_fps = len(self._fps_times) / sum(self._fps_times)
            logger.info("  Average FPS:      %.1f", avg_fps)
        logger.info("═══════════════════════════════════════════")


def main():
    parser = argparse.ArgumentParser(
        description="🚁 Drone Edge AI — Laptop Demo",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  python tools/demo_laptop.py                        # Webcam live
  python tools/demo_laptop.py --video sample.mp4     # From video file
  python tools/demo_laptop.py --record session.mp4   # Record output
  python tools/demo_laptop.py --config config/laptop.yaml
        """,
    )
    parser.add_argument(
        "--config", "-c",
        default="config/laptop.yaml",
        help="Config file (default: config/laptop.yaml)",
    )
    parser.add_argument(
        "--video", "-v",
        default=None,
        help="Video file path (overrides webcam)",
    )
    parser.add_argument(
        "--record", "-r",
        default=None,
        help="Record annotated output to MP4 file",
    )
    parser.add_argument(
        "--no-backend",
        action="store_true",
        default=True,
        help="Skip backend communication (default for demo)",
    )
    args = parser.parse_args()

    if not Path(args.config).exists():
        logger.error("Config not found: %s", args.config)
        logger.error("Available configs:")
        for f in Path("config").glob("*.yaml"):
            logger.error("  - %s", f)
        return

    demo = LaptopDemo(
        config_path=args.config,
        video_path=args.video,
        record_path=args.record,
        no_backend=args.no_backend,
    )
    demo.run()


if __name__ == "__main__":
    main()
