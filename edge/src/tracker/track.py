"""Track dataclass for ByteTrack."""

from __future__ import annotations

import enum
from dataclasses import dataclass, field

import numpy as np

from src.tracker.kalman_filter import KalmanFilter, bbox_to_z, z_to_bbox


class TrackState(enum.IntEnum):
    New = 0
    Tracked = 1
    Lost = 2
    Removed = 3


@dataclass
class STrack:
    """Single tracked object with Kalman filter state."""

    track_id: int
    bbox: tuple   # x1, y1, x2, y2
    confidence: float
    class_id: int
    class_name: str
    state: TrackState = TrackState.New
    age: int = 0
    hits: int = 0
    time_since_update: int = 0
    min_hits: int = 3
    kf: KalmanFilter = field(default_factory=KalmanFilter, repr=False)

    def __post_init__(self):
        self.kf.init(bbox_to_z(self.bbox))

    def predict(self) -> None:
        """Advance Kalman state one time step."""
        z = self.kf.predict()
        self.bbox = z_to_bbox(z)
        self.age += 1
        self.time_since_update += 1

    def update(self, bbox: tuple, confidence: float,
               class_id: int, class_name: str) -> None:
        """Update track with a new detection."""
        self.kf.update(bbox_to_z(bbox))
        self.bbox = bbox
        self.confidence = confidence
        self.class_id = class_id
        self.class_name = class_name
        self.hits += 1
        self.time_since_update = 0
        if self.state == TrackState.New and self.hits >= self.min_hits:
            self.state = TrackState.Tracked

    def mark_lost(self) -> None:
        self.state = TrackState.Lost

    def mark_removed(self) -> None:
        self.state = TrackState.Removed

    @property
    def is_confirmed(self) -> bool:
        return self.state == TrackState.Tracked
