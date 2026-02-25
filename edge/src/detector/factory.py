"""Detector factory — instantiate the correct backend from config."""

from __future__ import annotations

import logging

from src.config import DetectorConfig
from src.detector.base import BaseDetector

logger = logging.getLogger(__name__)


def create_detector(config: DetectorConfig) -> BaseDetector:
    """
    Factory: create detector from config backend setting.

    Supported backends: onnx, tflite, hailo
    """
    input_size = tuple(config.input_size)

    if config.backend == "onnx":
        from src.detector.onnx_detector import OnnxDetector

        det = OnnxDetector(
            model_path=config.model_path,
            classes=config.classes,
            input_size=input_size,
            conf_threshold=config.confidence_threshold,
            nms_threshold=config.nms_threshold,
            providers=config.onnx.providers,
        )

    elif config.backend == "tflite":
        from src.detector.tflite_detector import TFLiteDetector

        det = TFLiteDetector(
            model_path=config.model_path,
            classes=config.classes,
            input_size=input_size,
            conf_threshold=config.confidence_threshold,
            nms_threshold=config.nms_threshold,
            delegate=config.tflite.delegate,
            num_threads=config.tflite.num_threads,
        )

    elif config.backend == "hailo":
        from src.detector.hailo_detector import HailoDetector

        det = HailoDetector(
            model_path=config.model_path,
            classes=config.classes,
            input_size=input_size,
            conf_threshold=config.confidence_threshold,
            nms_threshold=config.nms_threshold,
            hef_path=config.hailo.hef_path,
            device_id=config.hailo.device_id,
        )

    else:
        raise ValueError(f"Unknown detector backend: {config.backend}")

    det.load_model()
    logger.info("Detector initialized: %s", config.backend)
    return det
