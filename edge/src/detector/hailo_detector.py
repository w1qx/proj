"""Hailo-8 M.2 accelerator detector."""

from __future__ import annotations

import logging

import cv2
import numpy as np

from src.detector.base import BaseDetector, Detection

logger = logging.getLogger(__name__)


class HailoDetector(BaseDetector):
    """YOLOv8 inference via Hailo Runtime (HEF model)."""

    def __init__(self, model_path: str, classes: list[str],
                 input_size: tuple[int, int],
                 conf_threshold: float = 0.35,
                 nms_threshold: float = 0.45,
                 hef_path: str | None = None,
                 device_id: str | None = None):
        super().__init__(model_path, classes, input_size, conf_threshold, nms_threshold)
        self.hef_path = hef_path or model_path
        self.device_id = device_id
        self._hef = None
        self._device = None
        self._network_group = None
        self._input_vstreams = None
        self._output_vstreams = None

    def load_model(self) -> None:
        """Load HEF model onto Hailo device."""
        try:
            from hailo_platform import (
                HEF,
                ConfigureParams,
                FormatType,
                HailoStreamInterface,
                InferVStreams,
                InputVStreamParams,
                OutputVStreamParams,
                VDevice,
            )
        except ImportError:
            raise ImportError(
                "Hailo SDK not installed. Install hailort package from "
                "https://hailo.ai/developer-zone/"
            )

        params = VDevice.create_params()
        if self.device_id:
            params.device_ids = [self.device_id]

        self._device = VDevice(params)
        self._hef = HEF(self.hef_path)

        configure_params = ConfigureParams.create_from_hef(
            self._hef, interface=HailoStreamInterface.PCIe
        )
        self._network_group = self._device.configure(self._hef, configure_params)[0]

        self._input_params = InputVStreamParams.make_from_network_group(
            self._network_group, quantized=False, format_type=FormatType.FLOAT32
        )
        self._output_params = OutputVStreamParams.make_from_network_group(
            self._network_group, quantized=False, format_type=FormatType.FLOAT32
        )

        logger.info("Hailo model loaded: %s (device: %s)", self.hef_path, self.device_id or "auto")

    def detect(self, frame: np.ndarray) -> list[Detection]:
        """Run Hailo inference on a BGR frame."""
        if self._network_group is None:
            raise RuntimeError("Model not loaded — call load_model() first")

        from hailo_platform import InferVStreams

        orig_h, orig_w = frame.shape[:2]

        # Preprocess
        img = cv2.resize(frame, self.input_size)
        img = cv2.cvtColor(img, cv2.COLOR_BGR2RGB)
        img = img.astype(np.float32) / 255.0
        input_tensor = np.expand_dims(img, axis=0)

        # Hailo infer
        with InferVStreams(
            self._network_group, self._input_params, self._output_params
        ) as pipeline:
            input_name = list(pipeline.get_input_vstream_infos())[0].name
            results = pipeline.infer({input_name: input_tensor})

        # Get first output
        output_name = list(results.keys())[0]
        output = results[output_name]

        return self._postprocess(output, orig_h, orig_w)

    def __del__(self):
        """Cleanup Hailo resources."""
        self._network_group = None
        self._device = None
