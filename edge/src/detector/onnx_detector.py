"""ONNX Runtime detector — CPU/GPU fallback backend."""

from __future__ import annotations

import logging

import numpy as np

from src.detector.base import BaseDetector, Detection

logger = logging.getLogger(__name__)


class OnnxDetector(BaseDetector):
    """YOLOv8 inference via ONNX Runtime."""

    def __init__(self, model_path: str, classes: list[str],
                 input_size: tuple[int, int],
                 conf_threshold: float = 0.35,
                 nms_threshold: float = 0.45,
                 providers: list[str] | None = None):
        super().__init__(model_path, classes, input_size, conf_threshold, nms_threshold)
        self.providers = providers or ["CPUExecutionProvider"]
        self._session = None

    def load_model(self) -> None:
        """Load the ONNX model into ORT session."""
        import onnxruntime as ort

        opts = ort.SessionOptions()
        opts.graph_optimization_level = ort.GraphOptimizationLevel.ORT_ENABLE_ALL
        opts.intra_op_num_threads = 4

        self._session = ort.InferenceSession(
            self.model_path,
            sess_options=opts,
            providers=self.providers,
        )
        input_info = self._session.get_inputs()[0]
        logger.info(
            "ONNX model loaded: %s (input: %s %s, providers: %s)",
            self.model_path,
            input_info.name,
            input_info.shape,
            self.providers,
        )

    def detect(self, frame: np.ndarray) -> list[Detection]:
        """Run ONNX inference on a BGR frame."""
        if self._session is None:
            raise RuntimeError("Model not loaded — call load_model() first")

        orig_h, orig_w = frame.shape[:2]
        input_tensor = self._preprocess(frame)

        input_name = self._session.get_inputs()[0].name
        outputs = self._session.run(None, {input_name: input_tensor})

        return self._postprocess(outputs[0], orig_h, orig_w)
