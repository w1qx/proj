"""Unit tests for ByteTrack tracker."""

from __future__ import annotations

import numpy as np
import pytest

from src.config import TrackerConfig
from src.detector.base import Detection
from src.tracker.byte_tracker import ByteTracker, _iou_batch
from src.tracker.kalman_filter import KalmanFilter, bbox_to_z, z_to_bbox
from src.tracker.track import STrack, TrackState


class TestKalmanFilter:
    def test_init_and_predict(self):
        kf = KalmanFilter()
        kf.init(np.array([100, 100, 50, 80], dtype=np.float32))
        pred = kf.predict()
        assert pred[0] == pytest.approx(100, abs=1)
        assert pred[1] == pytest.approx(100, abs=1)

    def test_update_corrects_state(self):
        kf = KalmanFilter()
        kf.init(np.array([100, 100, 50, 80], dtype=np.float32))
        kf.predict()
        updated = kf.update(np.array([105, 102, 52, 82], dtype=np.float32))
        assert updated[0] > 100  # Should move toward measurement


class TestCoordinateConversion:
    def test_bbox_to_z(self):
        z = bbox_to_z((10, 20, 110, 120))
        assert z[0] == pytest.approx(60)   # cx
        assert z[1] == pytest.approx(70)   # cy
        assert z[2] == pytest.approx(100)  # w
        assert z[3] == pytest.approx(100)  # h

    def test_z_to_bbox(self):
        bbox = z_to_bbox(np.array([60, 70, 100, 100]))
        assert bbox == (10, 20, 110, 120)

    def test_roundtrip(self):
        original = (50, 60, 200, 300)
        z = bbox_to_z(original)
        recovered = z_to_bbox(z)
        assert recovered == original


class TestIoU:
    def test_perfect_overlap(self):
        a = np.array([[0, 0, 100, 100]], dtype=np.float32)
        iou = _iou_batch(a, a)
        assert iou[0, 0] == pytest.approx(1.0, abs=0.01)

    def test_no_overlap(self):
        a = np.array([[0, 0, 50, 50]], dtype=np.float32)
        b = np.array([[100, 100, 200, 200]], dtype=np.float32)
        iou = _iou_batch(a, b)
        assert iou[0, 0] == pytest.approx(0.0, abs=0.01)

    def test_partial_overlap(self):
        a = np.array([[0, 0, 100, 100]], dtype=np.float32)
        b = np.array([[50, 50, 150, 150]], dtype=np.float32)
        iou = _iou_batch(a, b)
        assert 0 < iou[0, 0] < 1


class TestSTrack:
    def test_initial_state(self):
        track = STrack(track_id=1, bbox=(10, 20, 100, 200),
                       confidence=0.9, class_id=0, class_name="person")
        assert track.state == TrackState.New
        assert not track.is_confirmed

    def test_becomes_confirmed_after_hits(self):
        track = STrack(track_id=1, bbox=(10, 20, 100, 200),
                       confidence=0.9, class_id=0, class_name="person")
        for i in range(4):
            track.update((10 + i, 20, 100 + i, 200), 0.9, 0, "person")
        assert track.is_confirmed


class TestByteTracker:
    @pytest.fixture
    def config(self):
        return TrackerConfig(max_age=5, min_hits=2, iou_threshold=0.3)

    def test_creates_new_tracks(self, config):
        tracker = ByteTracker(config)
        dets = [
            Detection(class_id=0, class_name="person", confidence=0.9,
                      bbox=(10, 20, 100, 200)),
        ]
        tracks = tracker.update(dets)
        # First frame — track is New, not yet confirmed
        assert len(tracker.tracked) == 1

    def test_tracks_persist_across_frames(self, config):
        tracker = ByteTracker(config)

        for i in range(5):
            dets = [
                Detection(class_id=0, class_name="person", confidence=0.9,
                          bbox=(10 + i, 20, 100 + i, 200)),
            ]
            tracks = tracker.update(dets)

        # After multiple frames, track should be confirmed
        assert len(tracks) >= 1
        assert tracks[0].is_confirmed

    def test_removes_old_tracks(self, config):
        tracker = ByteTracker(config)

        # Create track
        for i in range(5):
            dets = [Detection(class_id=0, class_name="person", confidence=0.9,
                              bbox=(10, 20, 100, 200))]
            tracker.update(dets)

        # Remove object — send empty detections
        for _ in range(config.max_age + 2):
            tracker.update([])

        # Track should be removed
        assert len(tracker.lost) == 0 or all(
            t.time_since_update <= config.max_age for t in tracker.lost
        )

    def test_reset(self, config):
        tracker = ByteTracker(config)
        dets = [Detection(class_id=0, class_name="person", confidence=0.9,
                          bbox=(10, 20, 100, 200))]
        tracker.update(dets)
        tracker.reset()
        assert len(tracker.tracked) == 0
        assert len(tracker.lost) == 0
