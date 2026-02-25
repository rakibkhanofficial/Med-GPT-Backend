"""
Celery configuration for development
"""
from config.base import BaseConfig

class CeleryDevConfig(BaseConfig):
    """Development Celery configuration"""
    
    # Celery settings
    CELERY_TASK_ALWAYS_EAGER = True  # Run tasks synchronously for debugging
    CELERY_TASK_EAGER_PROPAGATES = True
    CELERY_WORKER_CONCURRENCY = 2
    CELERY_WORKER_PREFETCH_MULTIPLIER = 1
    
    # Beat schedule (minimal for dev)
    CELERY_BEAT_SCHEDULE = {
        'cleanup-temp-files': {
            'task': 'app.workers.tasks.cleanup_temp_files_task',
            'schedule': 3600,  # Every hour in dev
        },
    }
    
    # Task settings
    CELERY_TASK_SERIALIZER = 'json'
    CELERY_RESULT_SERIALIZER = 'json'
    CELERY_ACCEPT_CONTENT = ['json']
    CELERY_TIMEZONE = 'UTC'
    CELERY_ENABLE_UTC = True
    
    # Task timeouts (shorter for dev)
    CELERY_TASK_SOFT_TIME_LIMIT = 60  # 1 minute
    CELERY_TASK_TIME_LIMIT = 120  # 2 minutes