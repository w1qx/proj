# ── Build stage ──────────────────────────────────────────
FROM python:3.11-slim-bookworm AS builder

WORKDIR /build

RUN apt-get update && apt-get install -y --no-install-recommends \
    gcc g++ libglib2.0-0 libgl1 libgstreamer1.0-dev && \
    rm -rf /var/lib/apt/lists/*

COPY pyproject.toml ./
RUN pip install --no-cache-dir --prefix=/install ".[onnx]"

# ── Runtime stage ────────────────────────────────────────
FROM python:3.11-slim-bookworm AS runtime

# Non-root user
RUN groupadd -r droneai && useradd -r -g droneai -d /opt/edge -s /sbin/nologin droneai

WORKDIR /opt/edge

# Runtime libraries
RUN apt-get update && apt-get install -y --no-install-recommends \
    libglib2.0-0 libgl1 libgstreamer1.0-0 \
    gstreamer1.0-plugins-base gstreamer1.0-plugins-good \
    v4l-utils curl && \
    rm -rf /var/lib/apt/lists/*

# Copy installed packages
COPY --from=builder /install /usr/local

# Copy application
COPY . .

# Create data directories
RUN mkdir -p data/snapshots data/clips data logs && \
    chown -R droneai:droneai /opt/edge

USER droneai

# Health check
HEALTHCHECK --interval=30s --timeout=5s --start-period=10s --retries=3 \
    CMD curl -f http://localhost:8081/health || exit 1

# Camera device access (requires --device /dev/video0 at runtime)
# Run with: docker run --device /dev/video0 --privileged drone-edge-ai

CMD ["python", "-m", "src.main", "--config", "config/default.yaml"]
