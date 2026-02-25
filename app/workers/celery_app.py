"""Celery application instance."""

from __future__ import annotations

from celery import Celery

from app.core.config import settings

celery_app = Celery(
    "drone_security",
    broker=settings.celery_broker_url,
    backend=settings.celery_result_backend,
)

celery_app.conf.update(
    task_serializer="json",
    accept_content=["json"],
    result_serializer="json",
    timezone="UTC",
    enable_utc=True,
    task_track_started=True,
    task_acks_late=True,
    worker_prefetch_multiplier=1,
    # Retry policy
    task_default_retry_delay=30,
    task_max_retries=3,
    # Beat schedule
    beat_schedule={
        "cleanup-old-telemetry": {
            "task": "app.workers.tasks.cleanup_old_telemetry",
            "schedule": 3600.0,  # Every hour
        },
    },
)

celery_app.autodiscover_tasks(["app.workers"])
