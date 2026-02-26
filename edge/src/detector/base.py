"""Abstract base detector interface."""

from __future__ import annotations

import abc
from dataclasses import dataclass, field

import numpy as np


@dataclass
class Detection:
    """Single detection result."""
    class_id: int
    class_name: str
    confidence: float
    bbox: tuple[int, int, int, int]   # x1, y1, x2, y2 (absolute pixels)
    bbox_rel: tuple[float, float, float, float] | None = None  # normalized 0-1
    crop: np.ndarray | None = None     # optional thumbnail crop


class BaseDetector(abc.ABC):
    """Abstract detector — all backends implement this interface."""

    def __init__(self, model_path: str, classes: list[str], input_size: tuple[int, int],
                 conf_threshold: float = 0.35, nms_threshold: float = 0.45):
        self.model_path = model_path
        self.classes = classes
        self.input_size = input_size
        self.conf_threshold = conf_threshold
        self.nms_threshold = nms_threshold

    @abc.abstractmethod
    def load_model(self) -> None:
        """Load the model into memory / accelerator."""
        ...

    @abc.abstractmethod
    def detect(self, frame: np.ndarray) -> list[Detection]:
        """
        Run inference on a BGR frame.

        Args:
            frame: HWC BGR numpy array (original resolution).

        Returns:
            List of Detection objects in original frame coordinates.
        """
        ...

    def _nms(self, boxes: np.ndarray, scores: np.ndarray,
             threshold: float) -> list[int]:
        """Non-maximum suppression. Returns list of kept indices."""
        import cv2
        if len(boxes) == 0:
            return []
        indices = cv2.dnn.NMSBoxes(
            boxes.tolist(),
            scores.tolist(),
            self.conf_threshold,
            threshold,
        )
        if isinstance(indices, np.ndarray):
            return indices.flatten().tolist()
        return [i for i in indices] if indices else []

    def _preprocess(self, frame: np.ndarray) -> np.ndarray:
        """Standard YOLO preprocessing: resize, normalize, CHW, batch."""
        img = cv2.resize(frame, self.input_size)
        img = cv2.cvtColor(img, cv2.COLOR_BGR2RGB)
        img = img.astype(np.float32) / 255.0
        img = np.transpose(img, (2, 0, 1))
        return np.expand_dims(img, axis=0)

    def _postprocess(self, output: np.ndarray, orig_h: int, orig_w: int) -> list[Detection]:
        """
        Standard YOLOv8 postprocessing.

        output shape: (1, 4+num_classes, num_detections) or (1, num_det, 4+num_classes)
        """
        import cv2

        # Transpose if needed: YOLOv8 outputs (1, 4+C, N) → (N, 4+C)
        if output.ndim == 3:
            output = output[0]
        if output.ndim < 2 or output.size == 0:
            return []

        num_classes = len(self.classes)
        expected_features = 4 + num_classes  # cx, cy, w, h + one score per class

        # If output is (features, N) format → transpose to (N, features)
        if output.shape[1] != expected_features and output.shape[0] == expected_features:
            output = output.T

        if output.ndim < 2 or output.shape[1] < expected_features:
            return []

        detections: list[Detection] = []
        boxes_list = []
        scores_list = []
        class_ids = []

        for row in output:
            # Row: [cx, cy, w, h, cls0_score, cls1_score, ...]
            cx, cy, w, h = row[:4]
            class_scores = row[4:4 + num_classes]
            class_id = int(np.argmax(class_scores))
            confidence = float(class_scores[class_id])

            if confidence < self.conf_threshold:
                continue

            # Skip classes that are empty (filtered out in config)
            class_name = self.classes[class_id] if class_id < len(self.classes) else ""
            if not class_name:
                continue

            # Convert to pixel coordinates
            scale_x = orig_w / self.input_size[0]
            scale_y = orig_h / self.input_size[1]

            x1 = int((cx - w / 2) * scale_x)
            y1 = int((cy - h / 2) * scale_y)
            x2 = int((cx + w / 2) * scale_x)
            y2 = int((cy + h / 2) * scale_y)

            # Clamp
            x1 = max(0, x1)
            y1 = max(0, y1)
            x2 = min(orig_w, x2)
            y2 = min(orig_h, y2)

            boxes_list.append([x1, y1, x2 - x1, y2 - y1])  # xywh for NMS
            scores_list.append(confidence)
            class_ids.append(class_id)

        if not boxes_list:
            return []

        # NMS
        indices = cv2.dnn.NMSBoxes(boxes_list, scores_list,
                                    self.conf_threshold, self.nms_threshold)
        if isinstance(indices, np.ndarray):
            indices = indices.flatten().tolist()
        elif not indices:
            indices = []

        for i in indices:
            x, y, w, h = boxes_list[i]
            cid = class_ids[i]
            class_name = self.classes[cid] if cid < len(self.classes) else ""
            if not class_name:  # Skip filtered-out classes
                continue
            detections.append(Detection(
                class_id=cid,
                class_name=class_name,
                confidence=scores_list[i],
                bbox=(x, y, x + w, y + h),
                bbox_rel=(x / orig_w, y / orig_h, (x + w) / orig_w, (y + h) / orig_h),
            ))

        return detections


# Import cv2 at module level for _preprocess
import cv2  # noqa: E402
