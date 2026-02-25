"""Lightweight Kalman filter for bounding-box state estimation."""

from __future__ import annotations

import numpy as np


class KalmanFilter:
    """
    Linear Kalman filter for 2D bounding-box tracking.

    State: [cx, cy, w, h, vx, vy, vw, vh]
    Measurement: [cx, cy, w, h]
    """

    def __init__(self):
        # State transition matrix (constant velocity model)
        self.F = np.eye(8, dtype=np.float32)
        for i in range(4):
            self.F[i, i + 4] = 1.0

        # Observation matrix
        self.H = np.eye(4, 8, dtype=np.float32)

        # Process noise
        self.Q = np.eye(8, dtype=np.float32)
        self.Q[4:, 4:] *= 0.01

        # Measurement noise
        self.R = np.eye(4, dtype=np.float32) * 1.0

        # State and covariance
        self.x = np.zeros(8, dtype=np.float32)
        self.P = np.eye(8, dtype=np.float32) * 10.0

    def init(self, measurement: np.ndarray) -> None:
        """Initialize state from first measurement [cx, cy, w, h]."""
        self.x[:4] = measurement
        self.x[4:] = 0.0
        self.P = np.eye(8, dtype=np.float32) * 10.0

    def predict(self) -> np.ndarray:
        """Predict next state. Returns predicted [cx, cy, w, h]."""
        self.x = self.F @ self.x
        self.P = self.F @ self.P @ self.F.T + self.Q
        return self.x[:4].copy()

    def update(self, measurement: np.ndarray) -> np.ndarray:
        """Update state with measurement. Returns updated [cx, cy, w, h]."""
        y = measurement - self.H @ self.x  # Innovation
        S = self.H @ self.P @ self.H.T + self.R  # Innovation covariance
        K = self.P @ self.H.T @ np.linalg.inv(S)  # Kalman gain

        self.x = self.x + K @ y
        I = np.eye(8, dtype=np.float32)
        self.P = (I - K @ self.H) @ self.P

        return self.x[:4].copy()

    @property
    def state(self) -> np.ndarray:
        """Current state [cx, cy, w, h, vx, vy, vw, vh]."""
        return self.x.copy()


def bbox_to_z(bbox: tuple[int, int, int, int]) -> np.ndarray:
    """Convert (x1, y1, x2, y2) to [cx, cy, w, h]."""
    x1, y1, x2, y2 = bbox
    w = x2 - x1
    h = y2 - y1
    cx = x1 + w / 2
    cy = y1 + h / 2
    return np.array([cx, cy, w, h], dtype=np.float32)


def z_to_bbox(z: np.ndarray) -> tuple[int, int, int, int]:
    """Convert [cx, cy, w, h] to (x1, y1, x2, y2)."""
    cx, cy, w, h = z
    return (
        int(cx - w / 2),
        int(cy - h / 2),
        int(cx + w / 2),
        int(cy + h / 2),
    )
