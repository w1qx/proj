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
  7. Sends telemetry + alerts to the backend (unless --no-backend)

Usage:
    python tools/demo_laptop.py                           # Webcam + backend
    python tools/demo_laptop.py --video tests/sample.mp4  # Video file
    python tools/demo_laptop.py --no-backend              # Skip backend comms
    python tools/demo_laptop.py --record output.mp4       # Record session
"""

from __future__ import annotations

import argparse
import asyncio
import logging
import sys
import threading
import time
from collections import deque
from datetime import datetime, timezone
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


class BackendSender:
    """Async sender that posts telemetry and alerts to the backend."""

    def __init__(self, config):
        import queue as _queue_mod
        self.cfg = config.backend
        self.drone_id = config.drone.id
        self.gps = config.gps
        self._token = None
        self._token_expires = 0
        self.mission_id = None
        self._queue = _queue_mod.Queue(maxsize=100)
        self._running = False

    async def start(self):
        """Background task that drains the queue and sends to backend."""
        import queue as _queue_mod
        import httpx
        import websockets
        
        self._running = True
        self._client = httpx.AsyncClient(
            base_url=self.cfg.base_url,
            timeout=httpx.Timeout(15.0, connect=5.0),
        )

        # Authenticate first
        await self._login()
        await self._start_mission()

        logger.info("📡 Backend sender started — sending to %s", self.cfg.base_url)

        ws = None
        
        while self._running:
            try:
                payload_type, payload = self._queue.get(timeout=1.0)
            except _queue_mod.Empty:
                continue

            try:
                if payload_type == "telemetry":
                    await self._post(self.cfg.telemetry_endpoint, payload)
                elif payload_type == "telemetry_with_image":
                    telemetry_payload, frame_bytes = payload
                    try:
                        files = {"file": ("incident.jpg", frame_bytes, "image/jpeg")}
                        headers = {"Authorization": f"Bearer {self._token}"} if self._token else {}
                        resp = await self._client.post("/api/v1/media/upload", files=files, headers=headers)
                        if resp.status_code in (200, 201):
                            telemetry_payload["camera_frame_id"] = resp.json().get("url")
                        elif resp.status_code == 401:
                            await self._login()
                            headers = {"Authorization": f"Bearer {self._token}"}
                            resp = await self._client.post("/api/v1/media/upload", files=files, headers=headers)
                            if resp.status_code in (200, 201):
                                telemetry_payload["camera_frame_id"] = resp.json().get("url")
                    except Exception as e:
                        logger.error("Failed to upload snapshot: %s", e)
                    
                    await self._post(self.cfg.telemetry_endpoint, telemetry_payload)
                elif payload_type == "video_frame":
                    import websockets
                    if ws is None:
                        try:
                            current_ws_url = self.cfg.base_url.replace("http://", "ws://").replace("https://", "wss://")
                            current_ws_url = f"{current_ws_url}/ws/video?role=edge&drone_id={self.drone_id}&token={self._token}"
                            ws = await websockets.connect(current_ws_url)
                        except Exception as e:
                            logger.debug("Failed to connect WS: %s", e)
                            continue
                    
                    if ws:
                        try:
                            await ws.send(payload)
                        except websockets.exceptions.ConnectionClosed:
                            ws = None
                        except Exception as e:
                            ws = None
                            logger.warning("WS send error: %s", e)
                elif payload_type == "stop_mission":
                    await self._stop_mission()
                        
            except Exception as e:
                logger.warning("Backend send failed: %s", e)

        if ws:
            try:
                await ws.close()
            except Exception:
                pass
        await self._client.aclose()

    async def _login(self):
        try:
            resp = await self._client.post(
                "/api/v1/auth/login",
                json={
                    "username": self.cfg.auth.username,
                    "password": self.cfg.auth.password,
                },
            )
            resp.raise_for_status()
            data = resp.json()
            self._token = data["access_token"]
            self._token_expires = time.time() + data.get("expires_in", 1800) - 60
            logger.info("✅ Authenticated with backend")
        except Exception as e:
            logger.error("❌ Backend auth failed: %s", e)

    async def _start_mission(self):
        try:
            resp = await self._post(
                "/api/v1/missions/start",
                {"drone_id": self.drone_id, "notes": "Laptop Demo Live Session"},
            )
            self.mission_id = resp.get("id")
            logger.info("✅ Mission started: %s", self.mission_id)
        except Exception as e:
            logger.error("❌ Failed to start mission: %s", e)

    async def _stop_mission(self):
        if not self.mission_id:
            return
        try:
            await self._post(
                f"/api/v1/missions/{self.mission_id}/end",
                {"notes": "Laptop Demo Ended"},
            )
            logger.info("✅ Mission ended: %s", self.mission_id)
        except Exception as e:
            logger.error("❌ Failed to end mission: %s", e)

    async def _post(self, endpoint: str, payload: dict):
        if self._token and time.time() >= self._token_expires:
            await self._login()

        headers = {}
        if self._token:
            headers["Authorization"] = f"Bearer {self._token}"

        resp = await self._client.post(endpoint, json=payload, headers=headers)
        if resp.status_code == 401:
            await self._login()
            headers["Authorization"] = f"Bearer {self._token}"
            resp = await self._client.post(endpoint, json=payload, headers=headers)
        if resp.status_code == 422:
            logger.error("422 Data Error: %s -> payload=%s", resp.text, payload)
        resp.raise_for_status()
        return resp.json()

    def enqueue(self, payload_type: str, payload: dict):
        """Thread-safe enqueue from the OpenCV loop."""
        import queue as _queue_mod
        try:
            self._queue.put_nowait((payload_type, payload))
        except _queue_mod.Full:
            pass  # Drop if queue is full

    def stop(self):
        self._running = False


class LaptopDemo:
    """Live laptop demo with OpenCV window."""

    def __init__(self, config_path: str, video_path: str = None,
                 record_path: str = None, no_backend: bool = False):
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

        # Backend sender
        self.sender = None if no_backend else BackendSender(self.config)

        # Stats
        self._frame_count = 0
        self._fps_times: deque = deque(maxlen=60)
        self._total_detections = 0
        self._total_tracks = 0
        self._total_threats = 0
        self._sent_to_backend = 0

    def run(self) -> None:
        """Main demo loop with OpenCV window."""
        logger.info("═══════════════════════════════════════════")
        logger.info("  🚁 Drone Edge AI — Laptop Demo")
        logger.info("═══════════════════════════════════════════")
        logger.info("Config: %s", self.config.drone.name)
        logger.info("Backend: %s", "DISABLED" if self.no_backend else self.config.backend.base_url)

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

        # Start backend sender in background thread
        sender_thread = None
        loop = None
        if self.sender:
            loop = asyncio.new_event_loop()
            sender_thread = threading.Thread(
                target=lambda: loop.run_until_complete(self.sender.start()),
                daemon=True,
            )
            sender_thread.start()
            time.sleep(1)  # Give it a moment to authenticate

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
        last_telemetry_time = 0.0
        telemetry_interval = 2.0  # Send to backend every 2 seconds
        last_incident_upload_time = 0.0
        incident_upload_cooldown = 10.0  # limit image uploads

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
                    telemetry_meta = {
                        "battery_level": mock_battery,
                        "lat": self.config.gps.mock_lat,
                        "lon": self.config.gps.mock_lon,
                        "timestamp": time.time(),
                    }
                    threats = self.decision_engine.evaluate(detections, tracks, telemetry_meta)
                    self._total_threats += len(threats)

                # ── Annotate frame early for backend snapshots ──
                annotated = draw_detections(
                    frame, detections, tracks, threats,
                    self.config.stream.overlay,
                )

                if rules_enabled:
                    for t in threats:
                        emoji = SEVERITY_EMOJI.get(t.severity, "⚪")
                        logger.warning(
                            "%s THREAT [%s]: %s — %s",
                            emoji, t.severity, t.rule_type, t.title,
                        )

                    # ── Capture Incident Frame and Upload ──
                    if threats and self.sender and (time.time() - last_incident_upload_time) > incident_upload_cooldown:
                        last_incident_upload_time = time.time()
                        
                        telemetry_payload = {
                            "drone_id": self.config.drone.id,
                            "timestamp": datetime.now(timezone.utc).isoformat(),
                            "gps": {
                                "lat": self.config.gps.mock_lat,
                                "lon": self.config.gps.mock_lon,
                                "alt": self.config.gps.mock_alt,
                            },
                            "battery_level": round(mock_battery, 1),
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
                                        "w": int(d.bbox[2] - d.bbox[0]),
                                        "h": int(d.bbox[3] - d.bbox[1]),
                                    },
                                }
                                for d in detections
                            ],
                        }
                        if self.sender.mission_id:
                            telemetry_payload["mission_id"] = self.sender.mission_id
                        
                        # Encode high quality JPEG snapshot
                        ret_enc, buffer = cv2.imencode('.jpg', annotated, [int(cv2.IMWRITE_JPEG_QUALITY), 80])
                        if ret_enc:
                            self.sender.enqueue("telemetry_with_image", (telemetry_payload, buffer.tobytes()))
                            self._sent_to_backend += 1
                            
                        # Reset periodic timer so we don't spam telemetry immediately after
                        last_telemetry_time = time.time()

                # ── Send telemetry to backend periodically ──
                now = time.time()
                if self.sender and (now - last_telemetry_time) >= telemetry_interval:
                    last_telemetry_time = now
                    telemetry_payload = {
                        "drone_id": self.config.drone.id,
                        "timestamp": datetime.now(timezone.utc).isoformat(),
                        "gps": {
                            "lat": self.config.gps.mock_lat,
                            "lon": self.config.gps.mock_lon,
                            "alt": self.config.gps.mock_alt,
                        },
                        "battery_level": round(mock_battery, 1),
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
                                    "w": int(d.bbox[2] - d.bbox[0]),
                                    "h": int(d.bbox[3] - d.bbox[1]),
                                },
                            }
                            for d in detections
                        ],
                    }
                    if self.sender.mission_id:
                        telemetry_payload["mission_id"] = self.sender.mission_id
                    self.sender.enqueue("telemetry", telemetry_payload)
                    self._sent_to_backend += 1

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

                # Send video frame to backend
                if self.sender:
                    # Encode to JPEG to save bandwidth
                    ret_enc, buffer = cv2.imencode('.jpg', annotated, [int(cv2.IMWRITE_JPEG_QUALITY), 60])
                    if ret_enc:
                        import base64
                        b64_frame = base64.b64encode(buffer).decode('utf-8')
                        self.sender.enqueue("video_frame", f"data:image/jpeg;base64,{b64_frame}")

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
                    backend_info = f" | Sent: {self._sent_to_backend}" if self.sender else ""
                    logger.info(
                        "📊 Frame %d | FPS: %.1f | Detections: %d total | "
                        "Tracks: %d total | Threats: %d total%s",
                        self._frame_count, fps,
                        self._total_detections,
                        self._total_tracks,
                        self._total_threats,
                        backend_info,
                    )

        except KeyboardInterrupt:
            logger.info("Interrupted by user")
        finally:
            cap.release()
            if recorder:
                recorder.release()
            cv2.destroyAllWindows()
            if self.sender:
                self.sender.enqueue("stop_mission", None)
                time.sleep(0.5)  # allow queue to drain the stop post
                self.sender.stop()

            self._print_summary()

    def _draw_info_bar(self, frame: np.ndarray, fps: float,
                       det_count: int, track_count: int,
                       rules_on: bool, battery: float) -> None:
        """Draw a status bar at the bottom of the frame."""
        h, w = frame.shape[:2]
        bar_h = 35
        cv2.rectangle(frame, (0, h - bar_h), (w, h), (40, 40, 40), -1)

        backend_status = "OFF" if self.no_backend else f"ON({self._sent_to_backend})"
        text_parts = [
            f"FPS:{fps:.0f}",
            f"Det:{det_count}",
            f"Trk:{track_count}",
            f"Rules:{'ON' if rules_on else 'OFF'}",
            f"Bat:{battery:.0f}%",
            f"API:{backend_status}",
            "Q=quit S=snap R=reset T=toggle",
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
        if self.sender:
            logger.info("  Telemetry sent:   %d", self._sent_to_backend)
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
  python tools/demo_laptop.py                        # Webcam + backend
  python tools/demo_laptop.py --video sample.mp4     # From video file
  python tools/demo_laptop.py --no-backend           # Skip backend comms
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
        default=False,
        help="Skip backend communication",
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
