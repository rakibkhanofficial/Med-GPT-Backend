"""
Background workers and tasks
"""
from app.workers.tasks import (
    celery_app,
    send_email_task,
    process_image_task,
    cleanup_temp_files_task,
    generate_thumbnail_task,
    update_user_stats_task,
    process_webhook_task
)

__all__ = [
    "celery_app",
    "send_email_task",
    "process_image_task",
    "cleanup_temp_files_task",
    "generate_thumbnail_task",
    "update_user_stats_task",
    "process_webhook_task"
]