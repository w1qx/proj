# Drone Edge AI — Raspberry Pi 5

Edge-deployed security AI pipeline for Raspberry Pi 5 with optional Hailo-8 or Coral accelerator. Captures camera frames, runs YOLOv8 detection + ByteTrack tracking, evaluates threat rules, and communicates with the backend via REST/WebSocket.

## Architecture

```
Camera → Capture → Detector → Tracker → Decision Engine → Comm Layer → Backend
  │        (V4L2)   (ONNX/     (Byte-     (6 threat        ├─ REST (httpx)
  │                  TFLite/    Track +     rules)          ├─ WebSocket
  │                  Hailo)     Kalman)                     └─ Offline SQLite
  │
  └──→ Overlay → RTSP Server (GStreamer)
         │
         └──→ Media Uploader (S3 / snapshots + clips)
```

## Hardware

| Component | Supported |
|-----------|-----------|
| SBC | Raspberry Pi 5 (4GB/8GB) |
| Accelerator | Hailo-8 M.2, Coral USB, CPU-only |
| Camera | Pi Camera Module 3, CSI, USB webcam |
| OS | Ubuntu 22.04 64-bit, Raspberry Pi OS |

## Quick Start

### 1. Install

```bash
cd edge/
python -m venv .venv
source .venv/bin/activate
pip install -e ".[onnx,dev]"
# For Coral: pip install -e ".[coral,dev]"
```

### 2. Download Model

```bash
mkdir -p models
# YOLOv8 Nano ONNX (from Ultralytics)
pip install ultralytics
yolo export model=yolov8n.pt format=onnx imgsz=640
mv yolov8n.onnx models/
```

### 3. Configure

```bash
cp config/default.yaml config/local.yaml
# Edit config/local.yaml → set backend URL, drone ID, camera device
```

### 4. Run

```bash
# With camera
python -m src.main --config config/local.yaml

# Simulator mode (recorded video)
python -m src.main --config config/local.yaml --simulate path/to/video.mp4

# Debug mode
python -m src.main --config config/local.yaml --log-level DEBUG
```

### 5. Run Tests

```bash
python -m pytest tests/ -v
python -m pytest tests/ -v --cov=src --cov-report=html
```

## Detector Backends

| Backend | Config | Requirements |
|---------|--------|-------------|
| ONNX Runtime | `backend: onnx` | `pip install onnxruntime` |
| TFLite (CPU) | `backend: tflite`, `delegate: cpu` | `pip install tflite-runtime` |
| TFLite (Coral) | `backend: tflite`, `delegate: edgetpu` | Coral USB + `libedgetpu` |
| Hailo-8 | `backend: hailo` | Hailo SDK + M.2 HAT |

## Model Conversion

```bash
# PyTorch → ONNX
python tools/convert_model.py --model yolov8n.pt --format onnx

# ONNX → TFLite INT8
python tools/convert_model.py --model yolov8n.onnx --format tflite --quantize int8 --calib-data images/

# ONNX → Hailo HEF
python tools/convert_model.py --model yolov8n.onnx --format hailo --calib-data images/

# ONNX → TensorRT
python tools/convert_model.py --model yolov8n.onnx --format tensorrt --quantize fp16
```

## Alert Rules

| Rule | Severity | Trigger |
|------|----------|---------|
| Battery Low | OPERATIONAL | battery < 20% |
| Crowd | HIGH | persons > 5 in frame |
| Fire/Smoke | CRITICAL | fire or smoke detected |
| Weapon | CRITICAL | weapon-like object |
| Vehicle Schedule | MEDIUM | vehicle outside 06:00-22:00 |
| Geofence | HIGH | activity in restricted zone |

All rules support **cooldown dedup** (default 5 min per drone per rule type).

## Communication Flow

```
Detection → ThreatEvent
  ├─ WebSocket → backend /ws/alerts (< 100ms)
  ├─ REST fallback → POST /api/v1/drone/telemetry
  └─ Offline cache → SQLite → retry on reconnect
```

## Deployment

### Docker (ARM64)

```bash
docker build -t drone-edge-ai .
docker run --device /dev/video0 --privileged \
  -v $(pwd)/config:/opt/edge/config \
  -v $(pwd)/data:/opt/edge/data \
  drone-edge-ai
```

### systemd

```bash
sudo cp drone-edge.service /etc/systemd/system/
sudo systemctl daemon-reload
sudo systemctl enable drone-edge
sudo systemctl start drone-edge
# Logs: journalctl -u drone-edge -f
```

## Config Reference

See `config/default.yaml` for all settings. Key sections:

- `camera` — device, FPS, resolution, buffer size, simulator
- `detector` — backend, model path, thresholds, accelerator settings
- `tracker` — ByteTrack parameters (max_age, IoU, confidence bands)
- `rules` — threat thresholds, geofences, cooldown
- `backend` — API URLs, auth credentials, retry policy
- `health` — temp/battery/memory warning levels
- `stream` — RTSP port, overlay display options

## Project Structure

```
edge/
├── src/
│   ├── main.py              # CLI + pipeline orchestrator
│   ├── config.py             # Pydantic config loader
│   ├── capture.py            # V4L2 camera + ring buffer
│   ├── decision_engine.py    # 6 configurable threat rules
│   ├── health_monitor.py     # CPU/temp/battery + throttling
│   ├── uploader.py           # S3 media upload + LRU cache
│   ├── detector/
│   │   ├── base.py           # Abstract detector + YOLO postproc
│   │   ├── onnx_detector.py  # ONNX Runtime backend
│   │   ├── tflite_detector.py# TFLite + Coral Edge TPU
│   │   ├── hailo_detector.py # Hailo-8 M.2 backend
│   │   └── factory.py        # Backend selector
│   ├── tracker/
│   │   ├── byte_tracker.py   # ByteTrack + Hungarian matching
│   │   ├── kalman_filter.py  # Bbox Kalman filter
│   │   └── track.py          # STrack dataclass
│   ├── comm/
│   │   ├── client.py         # REST client (httpx)
│   │   ├── ws_client.py      # WebSocket client
│   │   └── offline_cache.py  # SQLite offline queue
│   └── stream/
│       ├── overlay.py        # BBox/label/HUD overlay
│       └── rtsp_server.py    # GStreamer RTSP output
├── config/default.yaml
├── tools/convert_model.py
├── tests/
├── docs/
├── Dockerfile
├── drone-edge.service
└── pyproject.toml
```
