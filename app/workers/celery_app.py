"""
Celery application initialization
"""
from celery import Celery
import os
from app.core.config import settings

def create_celery_app():
    """Create and configure Celery application"""
    
    # Determine environment
    env = os.getenv("ENVIRONMENT", "development")
    
    # Load appropriate config
    if env == "production":
        from config.production.celery import CeleryProdConfig as Config
    else:
        from config.development.celery import CeleryDevConfig as Config
    
    # Create Celery app
    celery_app = Celery(
        "medgpt",
        broker=Config.CELERY_BROKER_URL,
        backend=Config.CELERY_RESULT_BACKEND,
        include=["app.workers.tasks"]
    )
    
    # Update with config
    celery_app.conf.update(
        task_always_eager=Config.CELERY_TASK_ALWAYS_EAGER,
        task_serializer=Config.CELERY_TASK_SERIALIZER,
        accept_content=Config.CELERY_ACCEPT_CONTENT,
        result_serializer=Config.CELERY_RESULT_SERIALIZER,
        timezone=Config.CELERY_TIMEZONE,
        enable_utc=Config.CELERY_ENABLE_UTC,
        task_soft_time_limit=Config.CELERY_TASK_SOFT_TIME_LIMIT,
        task_time_limit=Config.CELERY_TASK_TIME_LIMIT,
        worker_concurrency=Config.CELERY_WORKER_CONCURRENCY,
        worker_prefetch_multiplier=Config.CELERY_WORKER_PREFETCH_MULTIPLIER,
        worker_max_tasks_per_child=Config.CELERY_WORKER_MAX_TASKS_PER_CHILD,
        result_expires=Config.CELERY_RESULT_EXPIRES,
        beat_schedule=Config.CELERY_BEAT_SCHEDULE,
        task_routes=getattr(Config, 'CELERY_TASK_ROUTES', {})
    )
    
    return celery_app

# Create global celery app instance
celery_app = create_celery_app()