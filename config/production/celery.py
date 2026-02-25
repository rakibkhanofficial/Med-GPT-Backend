"""
Celery configuration for production
"""
from config.base import BaseConfig

class CeleryProdConfig(BaseConfig):
    """Production Celery configuration"""
    
    # Celery settings
    CELERY_TASK_ALWAYS_EAGER = False
    CELERY_WORKER_CONCURRENCY = 8
    CELERY_WORKER_PREFETCH_MULTIPLIER = 4
    CELERY_WORKER_MAX_TASKS_PER_CHILD = 1000
    CELERY_WORKER_MAX_MEMORY_PER_CHILD = 200000  # 200MB
    
    # Broker settings
    CELERY_BROKER_CONNECTION_RETRY = True
    CELERY_BROKER_CONNECTION_MAX_RETRIES = 100
    CELERY_BROKER_POOL_LIMIT = 10
    
    # Result backend
    CELERY_RESULT_EXPIRES = 3600 * 24  # 24 hours
    CELERY_TASK_RESULT_EXPIRES = 3600 * 24
    
    # Task settings
    CELERY_TASK_SERIALIZER = 'json'
    CELERY_RESULT_SERIALIZER = 'json'
    CELERY_ACCEPT_CONTENT = ['json']
    CELERY_TIMEZONE = 'UTC'
    CELERY_ENABLE_UTC = True
    
    # Task timeouts
    CELERY_TASK_SOFT_TIME_LIMIT = 300  # 5 minutes
    CELERY_TASK_TIME_LIMIT = 600  # 10 minutes
    
    # Task routing
    CELERY_TASK_ROUTES = {
        'app.workers.tasks.send_email_task': {'queue': 'email'},
        'app.workers.tasks.process_image_task': {'queue': 'image'},
        'app.workers.tasks.cleanup_temp_files_task': {'queue': 'maintenance'},
        'app.workers.tasks.process_webhook_task': {'queue': 'webhook'},
    }
    
    # Beat schedule
    CELERY_BEAT_SCHEDULE = {
        'cleanup-temp-files': {
            'task': 'app.workers.tasks.cleanup_temp_files_task',
            'schedule': 3600 * 6,  # Every 6 hours
            'options': {'queue': 'maintenance'}
        },
        'update-user-stats': {
            'task': 'app.workers.tasks.update_user_stats_task',
            'schedule': 3600 * 24,  # Daily
            'options': {'queue': 'maintenance'}
        },
        'process-expired-subscriptions': {
            'task': 'app.workers.tasks.process_expired_subscriptions',
            'schedule': 3600 * 12,  # Twice daily
            'options': {'queue': 'billing'}
        },
        'send-subscription-reminders': {
            'task': 'app.workers.tasks.send_subscription_reminders',
            'schedule': 3600 * 24,  # Daily
            'options': {'queue': 'email'}
        },
        'generate-daily-report': {
            'task': 'app.workers.tasks.generate_daily_report',
            'schedule': 3600 * 24,  # Daily at midnight
            'options': {'queue': 'analytics'}
        }
    }