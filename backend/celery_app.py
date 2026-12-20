"""
Celery application configuration.
"""
from celery import Celery
from app.config import get_settings

settings = get_settings()

celery_app = Celery(
    "iqwave",
    broker=settings.redis_url,
    backend=settings.redis_url,
    include=["workers.tasks"],
)

celery_app.conf.update(
    task_serializer="json",
    result_serializer="json",
    accept_content=["json"],
    timezone="UTC",
    enable_utc=True,
    task_track_started=True,
    task_acks_late=True,
    worker_prefetch_multiplier=1,
    result_expires=86400,  # 24 hours
)

# Tasks live in workers.tasks and are registered via `include` above.
# Import them there directly to avoid a circular import with workers.tasks.
