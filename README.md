# Drone Security Monitoring Platform

Production-ready FastAPI backend for drone-based security monitoring. Ingests real-time telemetry, evaluates configurable alert rules, broadcasts alerts via WebSocket/Redis pub/sub, and exposes REST APIs for missions, reports, admin, and media.

## Architecture

```
┌──────────┐     ┌─────────────┐     ┌──────────────┐
│  Drone   │────▶│  Nginx/LB   │────▶│  FastAPI API  │
│  Fleet   │     │  (TLS term) │     │  (uvicorn)    │
└──────────┘     └─────────────┘     └──────┬───────┘
                                            │
                    ┌───────────────────────┼───────────────────────┐
                    │                       │                       │
              ┌─────▼─────┐         ┌──────▼──────┐         ┌─────▼─────┐
              │ PostgreSQL │         │    Redis    │         │   MinIO   │
              │  (async)   │         │ cache/pubsub│         │  (S3)     │
              └────────────┘         └──────┬──────┘         └───────────┘
                                            │
                                    ┌───────▼───────┐
                                    │ Celery Worker │
                                    │ Alert Engine  │
                                    └───────────────┘
```

## Tech Stack

| Component | Technology |
|-----------|-----------|
| API Framework | FastAPI (async) |
| Database | PostgreSQL + SQLAlchemy 2.0 (async) |
| Migrations | Alembic (async) |
| Cache / Pub/Sub | Redis 7 |
| Background Jobs | Celery + Redis broker |
| Auth | JWT (HS256/RS256) + RBAC |
| Storage | S3-compatible (MinIO / AWS S3) |
| Logging | structlog (JSON) |
| Monitoring | Prometheus + Sentry |
| Containerization | Docker + docker-compose |
| Orchestration | Kubernetes (optional) |

## Quick Start

### Prerequisites

- Python 3.11+
- Docker & docker-compose
- (Optional) `websocat` for WebSocket testing

### 1. Clone & Setup

```bash
cp .env.example .env
# Edit .env with your values
```

### 2. Run with Docker Compose

```bash
docker-compose up -d
```

Services started:
- **API**: http://localhost:8000 (docs at http://localhost:8000/docs)
- **PostgreSQL**: localhost:5432
- **Redis**: localhost:6379
- **MinIO Console**: http://localhost:9001
- **Nginx**: http://localhost:80

### 3. Run Migrations

```bash
docker-compose exec api alembic upgrade head
```

### 4. Create Initial Admin User

```bash
docker-compose exec api python -c "
import asyncio
from app.core.database import async_session_factory
from app.core.security import hash_password
from app.models.user import User, UserRole

async def create_admin():
    async with async_session_factory() as db:
        user = User(
            username='admin',
            email='admin@drone-security.local',
            hashed_password=hash_password('admin123!'),
            role=UserRole.admin,
        )
        db.add(user)
        await db.commit()
        print(f'Admin created: {user.id}')

asyncio.run(create_admin())
"
```

### 5. Test the API

```bash
# Health check
curl http://localhost:8000/health

# Login
curl -X POST http://localhost:8000/api/v1/auth/login \
  -H "Content-Type: application/json" \
  -d '{"username": "admin", "password": "admin123!"}'

# See docs/curl_examples.sh for full workflow
```

### 6. WebSocket Alerts

```bash
websocat "ws://localhost:8000/ws/alerts?token=YOUR_JWT_TOKEN"
# Or filtered by drone:
websocat "ws://localhost:8000/ws/alerts?token=YOUR_JWT_TOKEN&drone_id=DRONE_UUID"
```

## Local Development (without Docker)

```bash
# Create virtualenv
python -m venv .venv
source .venv/bin/activate

# Install deps
pip install -e ".[dev]"

# Start PostgreSQL & Redis (e.g., via brew or docker)
# Set DATABASE_URL and REDIS_URL in .env

# Run migrations
alembic upgrade head

# Start API server
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000

# Start Celery worker (separate terminal)
celery -A app.workers.celery_app worker --loglevel=info

# Start Celery beat (separate terminal)
celery -A app.workers.celery_app beat --loglevel=info
```

## API Endpoints

| Method | Path | Description | Auth |
|--------|------|-------------|------|
| GET | `/health` | Liveness probe | - |
| GET | `/ready` | Readiness probe (DB + Redis) | - |
| GET | `/metrics` | Prometheus metrics | - |
| POST | `/api/v1/auth/login` | Login → JWT tokens | - |
| POST | `/api/v1/auth/register` | Create user | Admin |
| POST | `/api/v1/auth/refresh` | Refresh access token | - |
| POST | `/api/v1/drone/telemetry` | Ingest telemetry | Auth |
| POST | `/api/v1/drone/telemetry/batch` | Batch ingest | Auth |
| POST | `/api/v1/missions/start` | Start mission | Auth |
| POST | `/api/v1/missions/{id}/end` | End mission | Auth |
| GET | `/api/v1/missions/{id}/report` | Mission report | Auth |
| GET | `/api/v1/drones` | List drones | Auth |
| POST | `/api/v1/drones` | Register drone | Admin |
| GET | `/api/v1/alerts` | List alerts (filtered) | Auth |
| PATCH | `/api/v1/alerts/{id}/acknowledge` | Acknowledge alert | Auth |
| GET | `/api/v1/statistics` | Period stats | Auth |
| POST | `/api/v1/media/upload` | Upload media | Auth |
| GET | `/api/v1/media/{key}/url` | Get signed URL | Auth |
| WS | `/ws/alerts` | Real-time alerts | JWT |

## Alert Rules

| Rule | Severity | Trigger |
|------|----------|---------|
| Battery Low | OPERATIONAL | battery_level < 20% (configurable) |
| Crowd Detected | HIGH | > 5 persons in frame (configurable) |
| Fire/Smoke | CRITICAL | Fire or smoke detection |
| Weapon Detected | CRITICAL | Weapon-like object detected |
| Vehicle Schedule | MEDIUM | Vehicle outside allowed hours |
| Geofence Violation | HIGH | Activity inside restricted zone |

All alerts feature **deduplication** with configurable cooldown (default: 5 minutes per drone per rule type).

## Running Tests

```bash
pip install -e ".[dev]"
python -m pytest tests/ -v
python -m pytest tests/ -v --cov=app --cov-report=html
```

## Kubernetes Deployment

```bash
# Apply manifests
kubectl apply -f k8s/deployment.yaml

# Check pods
kubectl get pods -l app=drone-security

# Port forward for testing
kubectl port-forward svc/drone-api-service 8000:80
```

## Grafana Dashboard Suggestions

| Panel | Query | Type |
|-------|-------|------|
| Telemetry ingestion rate | `rate(drone_telemetry_ingested_total[5m])` | Graph |
| Alerts by severity | `sum by (severity)(drone_alerts_created_total)` | Pie chart |
| Alert evaluation latency | `histogram_quantile(0.95, drone_alert_evaluation_seconds_bucket)` | Graph |
| Active WebSocket connections | `drone_ws_connections_total` | Stat |
| API request rate | `rate(http_requests_total[5m])` | Graph |
| API latency P95 | `histogram_quantile(0.95, http_request_duration_seconds_bucket)` | Graph |
| Error rate | `rate(http_requests_total{status=~"5.."}[5m])` | Graph |

## Project Structure

```
├── app/
│   ├── api/v1/          # REST API endpoints
│   ├── core/            # Config, DB, auth, middleware, metrics
│   ├── models/          # SQLAlchemy ORM models
│   ├── schemas/         # Pydantic schemas
│   ├── services/        # Business logic (alerts engine, storage)
│   ├── websocket/       # WebSocket handler + connection manager
│   ├── workers/         # Celery tasks
│   └── main.py          # FastAPI app factory
├── migrations/          # Alembic migration files
├── tests/               # pytest test suite
├── docs/                # Curl examples, Postman, security checklist
├── nginx/               # Nginx reverse proxy config
├── k8s/                 # Kubernetes manifests
├── docker-compose.yml
├── Dockerfile
└── pyproject.toml
```

## License

Proprietary — Internal use only.
