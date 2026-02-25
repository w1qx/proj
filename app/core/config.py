"""Application settings loaded from environment / .env file."""

from __future__ import annotations

from pydantic import field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Central settings — loaded once at startup."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    # ── App ──────────────────────────────────────────────
    app_name: str = "drone-security-platform"
    app_env: str = "development"
    debug: bool = False
    log_level: str = "INFO"
    secret_key: str = "change-me"

    # ── Database ─────────────────────────────────────────
    database_url: str = "postgresql+asyncpg://drone_user:CHANGE_ME@localhost:5432/drone_security"
    database_pool_size: int = 20
    database_max_overflow: int = 10

    # ── Redis ────────────────────────────────────────────
    redis_url: str = "redis://localhost:6379/0"
    redis_cache_ttl: int = 300

    # ── Celery ───────────────────────────────────────────
    celery_broker_url: str = "redis://localhost:6379/1"
    celery_result_backend: str = "redis://localhost:6379/2"

    # ── JWT ──────────────────────────────────────────────
    jwt_algorithm: str = "HS256"
    jwt_secret_key: str = "change-me-jwt-secret"
    jwt_access_token_expire_minutes: int = 30
    jwt_refresh_token_expire_minutes: int = 10080  # 7 days
    jwt_private_key_path: str | None = None
    jwt_public_key_path: str | None = None

    # ── S3 ───────────────────────────────────────────────
    s3_endpoint_url: str = "http://localhost:9000"
    s3_access_key_id: str = "minioadmin"
    s3_secret_access_key: str = "minioadmin"
    s3_bucket_name: str = "drone-media"
    s3_region: str = "us-east-1"
    s3_presigned_url_expiry: int = 3600

    # ── Alert Engine ─────────────────────────────────────
    alert_battery_threshold: int = 20
    alert_crowd_threshold: int = 5
    alert_cooldown_seconds: int = 300
    alert_vehicle_allowed_start: str = "06:00"
    alert_vehicle_allowed_end: str = "22:00"

    # ── Rate Limiting ────────────────────────────────────
    rate_limit_per_minute: int = 120
    rate_limit_burst: int = 20

    # ── CORS ─────────────────────────────────────────────
    cors_origins: list[str] = ["http://localhost:3000", "http://localhost:8080"]

    @field_validator("cors_origins", mode="before")
    @classmethod
    def parse_cors(cls, v: str | list[str]) -> list[str]:
        if isinstance(v, str):
            import json

            return json.loads(v)
        return v

    # ── Sentry ───────────────────────────────────────────
    sentry_dsn: str | None = None
    sentry_traces_sample_rate: float = 0.1

    # ── Prometheus ───────────────────────────────────────
    prometheus_enabled: bool = True

    @property
    def is_production(self) -> bool:
        return self.app_env == "production"


settings = Settings()
