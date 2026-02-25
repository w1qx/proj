"""TFLite detector — supports Coral Edge TPU delegate."""

from __future__ import annotations

import logging

import cv2
import numpy as np

from src.detector.base import BaseDetector, Detection

logger = logging.getLogger(__name__)


class TFLiteDetector(BaseDetector):
    """YOLOv8 inference via TFLite (with optional Coral Edge TPU)."""

    def __init__(self, model_path: str, classes: list[str],
                 input_size: tuple[int, int],
                 conf_threshold: float = 0.35,
                 nms_threshold: float = 0.45,
                 delegate: str = "cpu",
                 num_threads: int = 4):
        super().__init__(model_path, classes, input_size, conf_threshold, nms_threshold)
        self.delegate = delegate
        self.num_threads = num_threads
        self._interpreter = None

    def load_model(self) -> None:
        """Load TFLite model with optional Edge TPU delegate."""
        try:
            from tflite_runtime.interpreter import Interpreter, load_delegate
        except ImportError:
            # Fallback to tensorflow's tflite
            import tensorflow as tf
            Interpreter = tf.lite.Interpreter
            load_delegate = None

        delegates = []
        if self.delegate == "edgetpu" and load_delegate:
            try:
                delegates = [load_delegate("libedgetpu.so.1")]
                logger.info("Edge TPU delegate loaded")
            except Exception as e:
                logger.warning("Edge TPU not available, falling back to CPU: %s", e)

        self._interpreter = Interpreter(
            model_path=self.model_path,
            experimental_delegates=delegates if delegates else None,
            num_threads=self.num_threads,
        )
        self._interpreter.allocate_tensors()

        input_details = self._interpreter.get_input_details()
        output_details = self._interpreter.get_output_details()
        logger.info(
            "TFLite model loaded: %s (input shape: %s, dtype: %s)",
            self.model_path,
            input_details[0]["shape"],
            input_details[0]["dtype"],
        )

    def detect(self, frame: np.ndarray) -> list[Detection]:
        """Run TFLite inference on a BGR frame."""
        if self._interpreter is None:
            raise RuntimeError("Model not loaded — call load_model() first")

        orig_h, orig_w = frame.shape[:2]
        input_details = self._interpreter.get_input_details()
        output_details = self._interpreter.get_output_details()

        # Preprocess
        img = cv2.resize(frame, self.input_size)
        img = cv2.cvtColor(img, cv2.COLOR_BGR2RGB)

        # Match expected dtype
        input_dtype = input_details[0]["dtype"]
        if input_dtype == np.uint8:
            # Quantized model — no normalization
            input_tensor = np.expand_dims(img, axis=0).astype(np.uint8)
        else:
            img = img.astype(np.float32) / 255.0
            input_tensor = np.expand_dims(img, axis=0)

        # Check if NHWC or NCHW
        expected_shape = input_details[0]["shape"]
        if len(expected_shape) == 4 and expected_shape[1] == 3:
            # NCHW layout
            input_tensor = np.transpose(input_tensor, (0, 3, 1, 2))

        self._interpreter.set_tensor(input_details[0]["index"], input_tensor)
        self._interpreter.invoke()

        output = self._interpreter.get_tensor(output_details[0]["index"])

        # Dequantize if needed
        if input_dtype == np.uint8:
            scale = output_details[0].get("quantization_parameters", {}).get("scales", [1.0])
            zero_point = output_details[0].get("quantization_parameters", {}).get("zero_points", [0])
            if scale and zero_point:
                output = (output.astype(np.float32) - zero_point[0]) * scale[0]

        return self._postprocess(output, orig_h, orig_w)
