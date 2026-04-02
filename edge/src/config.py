"""Configuration loader — YAML → validated Pydantic models.

Uses Optional[X] instead of X | None for Python 3.9 compatibility.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any, Dict, List, Optional

import yaml
from pydantic import BaseModel, Field


class DroneConfig(BaseModel):
    id: str = "00000000-0000-0000-0000-000000000001"
    name: str = "Falcon-01"
    serial: str = "FLC-2024-001"


class CameraConfig(BaseModel):
    device: str = "/dev/video0"
    width: int = 640
    height: int = 480
    fps: int = 30
    format: str = "MJPG"
    auto_exposure: bool = True
    buffer_size: int = 90
    simulate: Optional[str] = None


class TFLiteConfig(BaseModel):
    delegate: str = "cpu"
    num_threads: int = 4


class HailoConfig(BaseModel):
    hef_path: str = "models/yolov8n.hef"
    device_id: Optional[str] = None


class OnnxConfig(BaseModel):
    providers: List[str] = ["CPUExecutionProvider"]


class DetectorConfig(BaseModel):
    backend: str = "onnx"
    model_path: str = "models/yolov8n.onnx"
    input_size: List[int] = [640, 640]
    confidence_threshold: float = 0.35
    nms_threshold: float = 0.45
    classes: List[str] = [
        "person", "bicycle", "car", "motorcycle", "", "bus", "", "truck", "", "",
        "", "", "", "", "", "", "", "", "", "",
        "", "", "", "", "", "", "", "", "", "",
        "", "", "", "", "baseball bat", "", "", "", "", "",
        "", "", "", "knife", "", "", "", "", "", "",
        "", "", "", "", "", "", "", "", "", "",
        "", "", "", "", "", "", "", "", "", "",
        "", "", "", "", "", "", "scissors", "", "", ""
    ]
    tflite: TFLiteConfig = TFLiteConfig()
    hailo: HailoConfig = HailoConfig()
    onnx: OnnxConfig = OnnxConfig()


class TrackerConfig(BaseModel):
    enabled: bool = True
    max_age: int = 30
    min_hits: int = 3
    iou_threshold: float = 0.3
    high_threshold: float = 0.6
    low_threshold: float = 0.1


class RulesConfig(BaseModel):
    battery_threshold: int = 20
    crowd_threshold: int = 1
    fire_types: List[str] = ["fire", "smoke"]
    weapon_types: List[str] = ["knife", "baseball bat", "scissors"]
    vehicle_allowed_start: str = "06:00"
    vehicle_allowed_end: str = "22:00"
    cooldown_seconds: int = 300
    geofences: List[Dict[str, Any]] = Field(default_factory=list)


class GPSConfig(BaseModel):
    source: str = "mock"
    port: str = "/dev/ttyACM0"
    baud: int = 9600
    mock_lat: float = 25.276987
    mock_lon: float = 55.296249
    mock_alt: float = 120.0


class AuthConfig(BaseModel):
    username: str = "admin"
    password: str = "admin123!"
    token: Optional[str] = None


class RetryConfig(BaseModel):
    max_attempts: int = 5
    base_delay: float = 1.0
    max_delay: float = 60.0
    backoff_factor: float = 2.0


class BackendConfig(BaseModel):
    base_url: str = "http://localhost:8000"
    telemetry_endpoint: str = "/api/v1/drone/telemetry"
    batch_endpoint: str = "/api/v1/drone/telemetry/batch"
    media_upload_endpoint: str = "/api/v1/media/upload"
    ws_alerts_url: str = "ws://localhost:8000/ws/alerts"
    auth: AuthConfig = AuthConfig()
    retry: RetryConfig = RetryConfig()
    telemetry_interval: float = 1.0
    batch_size: int = 10


class OfflineConfig(BaseModel):
    db_path: str = "data/offline_cache.db"
    max_size_mb: int = 500
    drain_interval: int = 30


class OverlayConfig(BaseModel):
    show_bbox: bool = True
    show_labels: bool = True
    show_confidence: bool = True
    show_tracker_id: bool = True
    show_threats: bool = True
    font_scale: float = 0.5
    bbox_thickness: int = 2


class StreamConfig(BaseModel):
    enabled: bool = True
    rtsp_port: int = 8554
    rtsp_path: str = "/live"
    overlay: OverlayConfig = OverlayConfig()


class MediaConfig(BaseModel):
    snapshot_dir: str = "data/snapshots"
    clip_dir: str = "data/clips"
    max_cache_mb: int = 1000
    clip_duration: int = 10
    clip_fps: int = 15
    upload_on_alert: bool = True


class HealthConfig(BaseModel):
    check_interval: int = 5
    temp_warning: int = 75
    temp_critical: int = 85
    min_fps: int = 5
    memory_warning_percent: int = 85
    battery_warning: int = 20
    battery_critical: int = 10
    health_port: int = 8081


class FlightConfig(BaseModel):
    enabled: bool = False
    connection: str = ""
    rtl_on_critical_battery: bool = True


class LoggingConfig(BaseModel):
    level: str = "INFO"
    format: str = "json"
    file: str = "logs/drone-edge.log"
    max_size_mb: int = 50
    backup_count: int = 5


class EdgeConfig(BaseModel):
    """Root configuration model."""
    drone: DroneConfig = DroneConfig()
    camera: CameraConfig = CameraConfig()
    detector: DetectorConfig = DetectorConfig()
    tracker: TrackerConfig = TrackerConfig()
    rules: RulesConfig = RulesConfig()
    gps: GPSConfig = GPSConfig()
    backend: BackendConfig = BackendConfig()
    offline: OfflineConfig = OfflineConfig()
    stream: StreamConfig = StreamConfig()
    media: MediaConfig = MediaConfig()
    health: HealthConfig = HealthConfig()
    flight: FlightConfig = FlightConfig()
    logging: LoggingConfig = LoggingConfig()


def load_config(path: "str | Path" = "config/default.yaml") -> EdgeConfig:
    """Load and validate configuration from a YAML file."""
    config_path = Path(path)
    if not config_path.exists():
        raise FileNotFoundError(f"Config file not found: {config_path}")

    with open(config_path) as f:
        raw = yaml.safe_load(f) or {}

    return EdgeConfig(**raw)
