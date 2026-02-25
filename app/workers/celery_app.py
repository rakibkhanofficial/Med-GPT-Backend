"""
Celery application initialization - Ultra simplified
"""
from celery import Celery
import os

# Get Redis URL from environment
redis_host = os.getenv("REDIS_HOST", "localhost")
redis_port = os.getenv("REDIS_PORT", "6379")
redis_url = f"redis://{redis_host}:{redis_port}/1"

# Create Celery app with minimal configuration
celery_app = Celery(
    "medgpt",
    broker=redis_url,
    backend=redis_url,
    include=["app.workers.tasks"]
)

# Basic configuration
celery_app.conf.update(
    task_serializer="json",
    accept_content=["json"],
    result_serializer="json",
    timezone="UTC",
    enable_utc=True,
    task_track_started=True,
)

# Optional: Add beat schedule if needed
from celery.schedules import crontab
celery_app.conf.beat_schedule = {
    'cleanup-temp-files': {
        'task': 'app.workers.tasks.cleanup_temp_files_task',
        'schedule': 3600.0,  # Every hour
    },
}

print(f"✅ Celery app initialized with broker: {redis_url}")