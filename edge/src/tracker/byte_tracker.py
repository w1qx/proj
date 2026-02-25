"""ByteTrack multi-object tracker."""

from __future__ import annotations

import logging

import numpy as np

from src.config import TrackerConfig
from src.detector.base import Detection
from src.tracker.track import STrack, TrackState

logger = logging.getLogger(__name__)


def _iou_batch(bboxes_a: np.ndarray, bboxes_b: np.ndarray) -> np.ndarray:
    """Compute IoU matrix between two sets of bboxes (x1,y1,x2,y2)."""
    x1 = np.maximum(bboxes_a[:, 0:1], bboxes_b[:, 0].T)
    y1 = np.maximum(bboxes_a[:, 1:2], bboxes_b[:, 1].T)
    x2 = np.minimum(bboxes_a[:, 2:3], bboxes_b[:, 2].T)
    y2 = np.minimum(bboxes_a[:, 3:4], bboxes_b[:, 3].T)

    inter = np.maximum(0, x2 - x1) * np.maximum(0, y2 - y1)

    area_a = (bboxes_a[:, 2] - bboxes_a[:, 0]) * (bboxes_a[:, 3] - bboxes_a[:, 1])
    area_b = (bboxes_b[:, 2] - bboxes_b[:, 0]) * (bboxes_b[:, 3] - bboxes_b[:, 1])

    union = area_a[:, None] + area_b[None, :] - inter
    return inter / (union + 1e-6)


def _linear_assignment(cost_matrix: np.ndarray, threshold: float):
    """Hungarian algorithm matching with threshold gating."""
    from scipy.optimize import linear_sum_assignment

    if cost_matrix.size == 0:
        return [], list(range(cost_matrix.shape[0])), list(range(cost_matrix.shape[1]))

    row_ind, col_ind = linear_sum_assignment(cost_matrix)

    matches = []
    unmatched_a = list(range(cost_matrix.shape[0]))
    unmatched_b = list(range(cost_matrix.shape[1]))

    for r, c in zip(row_ind, col_ind):
        if cost_matrix[r, c] > threshold:
            continue
        matches.append((r, c))
        if r in unmatched_a:
            unmatched_a.remove(r)
        if c in unmatched_b:
            unmatched_b.remove(c)

    return matches, unmatched_a, unmatched_b


class ByteTracker:
    """
    ByteTrack — two-stage association tracker.

    1. Associate high-confidence detections with existing tracks.
    2. Associate remaining low-confidence detections with unmatched tracks.
    3. Init new tracks from unmatched high-confidence detections.
    """

    _id_counter = 0

    def __init__(self, config: TrackerConfig):
        self.cfg = config
        self.tracked: list[STrack] = []
        self.lost: list[STrack] = []

    @classmethod
    def _next_id(cls) -> int:
        cls._id_counter += 1
        return cls._id_counter

    def update(self, detections: list[Detection]) -> list[STrack]:
        """
        Update tracker with new detections. Returns list of active tracks.
        """
        # Split into high / low confidence
        high_dets = [d for d in detections if d.confidence >= self.cfg.high_threshold]
        low_dets = [d for d in detections if self.cfg.low_threshold <= d.confidence < self.cfg.high_threshold]

        # Predict all existing tracks
        for track in self.tracked + self.lost:
            track.predict()

        # ── Stage 1: Associate high-confidence with ALL existing tracks ──
        # Include New-state tracks so they can accumulate hits → Tracked
        active_tracks = list(self.tracked)

        if active_tracks and high_dets:
            track_bboxes = np.array([t.bbox for t in active_tracks], dtype=np.float32)
            det_bboxes = np.array([d.bbox for d in high_dets], dtype=np.float32)
            iou_matrix = _iou_batch(track_bboxes, det_bboxes)
            cost_matrix = 1.0 - iou_matrix

            matches, unmatched_tracks, unmatched_dets = _linear_assignment(
                cost_matrix, 1.0 - self.cfg.iou_threshold
            )

            for t_idx, d_idx in matches:
                d = high_dets[d_idx]
                active_tracks[t_idx].update(d.bbox, d.confidence, d.class_id, d.class_name)

            unmatched_track_list = [active_tracks[i] for i in unmatched_tracks]
            unmatched_det_list = [high_dets[i] for i in unmatched_dets]
        else:
            unmatched_track_list = list(active_tracks)
            unmatched_det_list = list(high_dets)

        # ── Stage 2: Associate low-confidence with remaining tracks ──
        if unmatched_track_list and low_dets:
            track_bboxes = np.array([t.bbox for t in unmatched_track_list], dtype=np.float32)
            det_bboxes = np.array([d.bbox for d in low_dets], dtype=np.float32)
            iou_matrix = _iou_batch(track_bboxes, det_bboxes)
            cost_matrix = 1.0 - iou_matrix

            matches, still_unmatched, _ = _linear_assignment(
                cost_matrix, 1.0 - self.cfg.iou_threshold
            )

            for t_idx, d_idx in matches:
                d = low_dets[d_idx]
                unmatched_track_list[t_idx].update(d.bbox, d.confidence, d.class_id, d.class_name)

            unmatched_track_list = [unmatched_track_list[i] for i in still_unmatched]

        # Mark unmatched tracks as lost
        for track in unmatched_track_list:
            track.mark_lost()
            self.lost.append(track)
        self.tracked = [t for t in self.tracked if t.state != TrackState.Lost]

        # Try to re-match lost tracks with unmatched detections
        if self.lost and unmatched_det_list:
            lost_bboxes = np.array([t.bbox for t in self.lost], dtype=np.float32)
            det_bboxes = np.array([d.bbox for d in unmatched_det_list], dtype=np.float32)
            iou_matrix = _iou_batch(lost_bboxes, det_bboxes)
            cost_matrix = 1.0 - iou_matrix

            matches, _, still_unmatched_dets = _linear_assignment(
                cost_matrix, 1.0 - self.cfg.iou_threshold
            )

            for t_idx, d_idx in matches:
                d = unmatched_det_list[d_idx]
                track = self.lost[t_idx]
                track.update(d.bbox, d.confidence, d.class_id, d.class_name)
                track.state = TrackState.Tracked
                self.tracked.append(track)

            matched_lost = {t_idx for t_idx, _ in matches}
            self.lost = [t for i, t in enumerate(self.lost) if i not in matched_lost]
            unmatched_det_list = [unmatched_det_list[i] for i in still_unmatched_dets]

        # ── Init new tracks from unmatched high-conf detections ──
        for d in unmatched_det_list:
            new_track = STrack(
                track_id=self._next_id(),
                bbox=d.bbox,
                confidence=d.confidence,
                class_id=d.class_id,
                class_name=d.class_name,
                min_hits=self.cfg.min_hits,
            )
            self.tracked.append(new_track)

        # Remove old lost tracks
        self.lost = [t for t in self.lost if t.time_since_update <= self.cfg.max_age]

        # Return confirmed tracks
        return [t for t in self.tracked if t.is_confirmed]

    def reset(self) -> None:
        """Clear all tracks."""
        self.tracked.clear()
        self.lost.clear()
        ByteTracker._id_counter = 0
