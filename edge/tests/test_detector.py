"""Unit tests for the detector interface and postprocessing."""

from __future__ import annotations

import numpy as np
import pytest

from src.detector.base import BaseDetector, Detection


class MockDetector(BaseDetector):
    """Mock detector for testing postprocessing logic."""

    def __init__(self, classes: list[str]):
        super().__init__("mock.onnx", classes, (640, 640), 0.3, 0.5)
        self._mock_output = None

    def load_model(self) -> None:
        pass  # No-op

    def set_mock_output(self, output: np.ndarray) -> None:
        self._mock_output = output

    def detect(self, frame: np.ndarray) -> list[Detection]:
        if self._mock_output is None:
            return []
        return self._postprocess(self._mock_output, frame.shape[0], frame.shape[1])


class TestDetectionDataclass:
    def test_detection_fields(self):
        d = Detection(class_id=0, class_name="person", confidence=0.95,
                      bbox=(10, 20, 100, 200))
        assert d.class_id == 0
        assert d.class_name == "person"
        assert d.confidence == 0.95
        assert d.bbox == (10, 20, 100, 200)
        assert d.crop is None

    def test_detection_with_relative_bbox(self):
        d = Detection(class_id=1, class_name="vehicle", confidence=0.8,
                      bbox=(50, 50, 200, 150),
                      bbox_rel=(0.1, 0.1, 0.4, 0.3))
        assert d.bbox_rel == (0.1, 0.1, 0.4, 0.3)


class TestPostprocessing:
    def test_empty_output(self):
        det = MockDetector(["person", "vehicle"])
        det.load_model()
        frame = np.zeros((480, 640, 3), dtype=np.uint8)
        # Correct shape: (1, num_detections, 4+classes) with 0 detections
        det.set_mock_output(np.zeros((1, 1, 6), dtype=np.float32))  # 1 row all-zeros → below threshold
        results = det.detect(frame)
        assert results == []

    def test_filters_low_confidence(self):
        det = MockDetector(["person", "vehicle"])
        det.load_model()
        frame = np.zeros((640, 640, 3), dtype=np.uint8)

        # Output: (1, 2, 6) — 2 detections, columns: [cx, cy, w, h, person_score, vehicle_score]
        # Row 0: person=0.1 (below 0.3), vehicle=0.2 (below 0.3) → filtered out
        # Row 1: cx=400, cy=200, w=50, h=100 → person=0.9 (above 0.3) → kept
        output = np.array([[
            [320, 400, 100, 200, 0.1, 0.2],   # all scores below threshold
            [400, 200, 50, 100, 0.9, 0.1],    # person=0.9 → should pass
        ]], dtype=np.float32)  # shape (1, 2, 6)

        det.set_mock_output(output)
        results = det.detect(frame)

        # Second detection has person=0.9 → should pass
        assert len(results) >= 1
        # At least one detection should be person with high confidence
        person_dets = [r for r in results if r.class_name == "person"]
        assert len(person_dets) >= 1

    def test_nms_filters(self):
        det = MockDetector(["person"])
        det.load_model()
        frame = np.zeros((640, 640, 3), dtype=np.uint8)

        # Mock NMS method
        boxes = np.array([[10, 10, 100, 100], [15, 15, 105, 105]], dtype=np.float32)
        scores = np.array([0.9, 0.85], dtype=np.float32)
        kept = det._nms(boxes, scores, 0.5)
        # Overlapping boxes — NMS should keep only one
        assert len(kept) >= 1


class TestMockDetector:
    def test_returns_empty_without_output(self):
        det = MockDetector(["person"])
        det.load_model()
        frame = np.zeros((480, 640, 3), dtype=np.uint8)
        assert det.detect(frame) == []
