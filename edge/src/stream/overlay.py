"""OpenCV overlay — draw bboxes, labels, tracker IDs, and threat severity on frames."""

from __future__ import annotations

import cv2
import numpy as np

from src.config import OverlayConfig
from src.decision_engine import ThreatEvent
from src.detector.base import Detection
from src.tracker.track import STrack

# Color palette (BGR)
COLORS = {
    "person": (0, 255, 0),       # Green
    "vehicle": (255, 165, 0),    # Orange
    "fire": (0, 0, 255),         # Red
    "smoke": (0, 100, 255),      # Dark Orange
    "weapon": (0, 0, 200),       # Dark Red
    "default": (255, 255, 0),    # Cyan
}

SEVERITY_COLORS = {
    "LOW": (0, 200, 0),
    "MEDIUM": (0, 200, 255),
    "HIGH": (0, 100, 255),
    "CRITICAL": (0, 0, 255),
    "OPERATIONAL": (200, 200, 0),
}


def draw_detections(
    frame: np.ndarray,
    detections: list[Detection],
    tracks: list[STrack] | None = None,
    threats: list[ThreatEvent] | None = None,
    config: OverlayConfig | None = None,
) -> np.ndarray:
    """
    Draw bounding boxes, labels, confidence, tracker IDs, and threat badges.

    Args:
        frame: BGR image (will be modified in-place).
        detections: Raw detection results.
        tracks: Confirmed ByteTrack tracks (optional — used for IDs).
        threats: Active threat events (optional — shown as badges).
        config: Overlay display settings.

    Returns:
        Annotated frame.
    """
    cfg = config or OverlayConfig()
    annotated = frame.copy()

    # Build track ID lookup by bbox proximity
    track_map: dict[int, STrack] = {}
    if tracks:
        for t in tracks:
            track_map[t.track_id] = t

    # Draw detections / tracks
    items_to_draw = tracks if tracks else detections

    for item in items_to_draw:
        if isinstance(item, STrack):
            x1, y1, x2, y2 = item.bbox
            class_name = item.class_name
            conf = item.confidence
            track_id = item.track_id
        else:
            x1, y1, x2, y2 = item.bbox
            class_name = item.class_name
            conf = item.confidence
            track_id = None

        color = COLORS.get(class_name.lower(), COLORS["default"])

        # Bounding box
        if cfg.show_bbox:
            cv2.rectangle(annotated, (x1, y1), (x2, y2), color, cfg.bbox_thickness)

        # Label + confidence
        parts = []
        if cfg.show_labels:
            parts.append(class_name)
        if cfg.show_confidence:
            parts.append(f"{conf:.2f}")
        if cfg.show_tracker_id and track_id is not None:
            parts.append(f"ID:{track_id}")

        if parts:
            label = " | ".join(parts)
            font = cv2.FONT_HERSHEY_SIMPLEX
            (tw, th), baseline = cv2.getTextSize(label, font, cfg.font_scale, 1)
            cv2.rectangle(annotated, (x1, y1 - th - 8), (x1 + tw + 4, y1), color, -1)
            cv2.putText(
                annotated, label, (x1 + 2, y1 - 4),
                font, cfg.font_scale, (0, 0, 0), 1, cv2.LINE_AA,
            )

    # Draw threat badges
    if cfg.show_threats and threats:
        y_offset = 30
        for event in threats:
            badge_color = SEVERITY_COLORS.get(event.severity, (128, 128, 128))
            text = f"⚠ {event.severity}: {event.title}"
            font = cv2.FONT_HERSHEY_SIMPLEX
            (tw, th), _ = cv2.getTextSize(text, font, 0.6, 2)
            cv2.rectangle(annotated, (10, y_offset - th - 5), (15 + tw, y_offset + 5), badge_color, -1)
            cv2.putText(
                annotated, text, (12, y_offset),
                font, 0.6, (255, 255, 255), 2, cv2.LINE_AA,
            )
            y_offset += th + 15

    # FPS / timestamp overlay (top-right corner)
    return annotated


def draw_hud(frame: np.ndarray, fps: float, battery: float,
             detection_count: int, track_count: int) -> np.ndarray:
    """Draw heads-up display with system stats."""
    h, w = frame.shape[:2]
    font = cv2.FONT_HERSHEY_SIMPLEX
    scale = 0.45
    color = (200, 200, 200)

    lines = [
        f"FPS: {fps:.1f}",
        f"Battery: {battery:.0f}%",
        f"Detections: {detection_count}",
        f"Tracks: {track_count}",
    ]

    y = 20
    for line in lines:
        (tw, th), _ = cv2.getTextSize(line, font, scale, 1)
        cv2.putText(frame, line, (w - tw - 10, y), font, scale, color, 1, cv2.LINE_AA)
        y += th + 8

    return frame
