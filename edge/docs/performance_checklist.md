# Performance Tuning Checklist — Drone Edge AI

## Target Performance

| Accelerator | Expected FPS | Model | Notes |
|-------------|:------------:|-------|-------|
| ONNX (CPU only) | 5–10 | YOLOv8n | Raspberry Pi 5, 4 threads |
| Coral USB | 15–25 | YOLOv8n INT8 | USB 3.0 required |
| Hailo-8 M.2 | 25–40 | YOLOv8n | M.2 HAT required |
| None (mock) | ∞ | — | Simulator mode |

## Model Selection

| Model | Size | mAP50 | Latency (Pi5 CPU) | Recommended Use |
|-------|------|-------|:------------------:|-----------------|
| YOLOv8n | 6.2 MB | 37.3 | ~150ms | **Default** — best for Pi |
| YOLOv8s | 21.5 MB | 44.9 | ~400ms | Better accuracy, slower |
| YOLOv8m | 49.7 MB | 50.2 | ~900ms | Not recommended for Pi |

## Quantization Impact

| Format | Size Reduction | Speed Gain | Accuracy Drop |
|--------|:--------------:|:----------:|:-------------:|
| FP32 → FP16 | ~50% | 1.5–2× | < 0.5% mAP |
| FP32 → INT8 | ~75% | 2–4× | 1–3% mAP |

## Memory Budget

| Component | Memory |
|-----------|--------|
| OS + Python | ~400 MB |
| ONNX Runtime | ~200 MB |
| OpenCV frames | ~50 MB |
| Ring buffer (90 frames) | ~80 MB |
| Detection model | ~100 MB |
| **Total estimate** | **~830 MB** |
| Raspberry Pi 5 (4GB) | 3.2 GB remaining |
| Raspberry Pi 5 (8GB) | 7.2 GB remaining |

## Thermal Management

| Temperature | Action |
|:-----------:|--------|
| < 70°C | Normal operation (30 FPS target) |
| 70-80°C | Reduce to 15 FPS |
| 80-85°C | Reduce to 5 FPS |
| > 85°C | Minimum FPS (5), log critical warning |

**Tips:**
- Use an active cooler or heatsink
- The official Raspberry Pi 5 Active Cooler is recommended
- Avoid enclosed cases without ventilation
- Monitor with: `vcgencmd measure_temp`

## Pipeline Optimization

1. **Thread separation** — capture runs on dedicated thread, detection on main thread
2. **Batch size = 1** — lowest latency for real-time
3. **Ring buffer** — O(1) append with `collections.deque`
4. **Async I/O** — all network calls are async (httpx, websockets)
5. **Lazy frame encoding** — JPEG encoding only on alert (not every frame)
6. **NMS on CPU** — OpenCV DNN NMS is fast enough
7. **Track prediction only** — Kalman predict is ~0.01ms per track

## Network Optimization

| Strategy | Benefit |
|----------|---------|
| Batch telemetry | Reduced overhead: 1 request per N frames |
| SQLite offline cache | Survives network drops and reboots |
| WebSocket for alerts | Sub-second latency for threat events |
| JPEG quality 80 | 40% smaller than quality 95 |
| Signed URL uploads | Direct-to-S3, bypasses API server |

## Example Performance Log

```json
{"time": "2024-01-15T12:00:01", "frame_id": 100, "fps": 18.5, "detections": 3, "tracks": 2, "inference_ms": 52.3, "cpu_percent": 45.2, "temp": 62.1, "memory_mb": 820}
{"time": "2024-01-15T12:00:02", "frame_id": 200, "fps": 19.1, "detections": 5, "tracks": 4, "inference_ms": 48.7, "cpu_percent": 48.5, "temp": 63.0, "memory_mb": 825}
{"time": "2024-01-15T12:00:05", "frame_id": 500, "fps": 17.8, "detections": 2, "tracks": 2, "inference_ms": 55.1, "cpu_percent": 52.0, "temp": 65.4, "memory_mb": 830}
```

## Profiling Commands

```bash
# CPU profile
python -m cProfile -o profile.prof -m src.main --config config/default.yaml --simulate test.mp4

# View profile
python -m pstats profile.prof

# Monitor resources in real-time
htop
watch -n 1 'vcgencmd measure_temp && vcgencmd get_throttled'

# GPU memory (if accelerator)
# Coral: check with lsusb
# Hailo: hailortcli monitor
```
