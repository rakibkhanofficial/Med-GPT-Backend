"""
Celery-specific configuration that doesn't depend on complex Pydantic settings
"""
import os
from typing import List, Optional

# Simple environment variable access for Celery
def get_env(key: str, default: str = "") -> str:
    return os.getenv(key, default)

def get_env_bool(key: str, default: bool = False) -> bool:
    val = os.getenv(key, str(default)).lower()
    return val in ('true', '1', 't', 'yes', 'y')

def get_env_int(key: str, default: int = 0) -> int:
    try:
        return int(os.getenv(key, str(default)))
    except (ValueError, TypeError):
        return default

def get_env_list(key: str, default: List[str] = None) -> List[str]:
    if default is None:
        default = []
    val = os.getenv(key, "")
    if not val:
        return default
    return [item.strip() for item in val.split(",")]

# Celery Configuration
CELERY_BROKER_URL = get_env("REDIS_URL", f"redis://{get_env('REDIS_HOST', 'localhost')}:{get_env('REDIS_PORT', '6379')}/1")
CELERY_RESULT_BACKEND = get_env("REDIS_URL", f"redis://{get_env('REDIS_HOST', 'localhost')}:{get_env('REDIS_PORT', '6379')}/2")

# Environment
ENVIRONMENT = get_env("ENVIRONMENT", "development")
DEBUG = get_env_bool("DEBUG", ENVIRONMENT == "development")

# Redis settings
REDIS_HOST = get_env("REDIS_HOST", "localhost")
REDIS_PORT = get_env_int("REDIS_PORT", 6379)

# Task settings
CELERY_TASK_ALWAYS_EAGER = get_env_bool("CELERY_TASK_ALWAYS_EAGER", DEBUG)
CELERY_TASK_EAGER_PROPAGATES = get_env_bool("CELERY_TASK_EAGER_PROPAGATES", DEBUG)
CELERY_WORKER_CONCURRENCY = get_env_int("CELERY_WORKER_CONCURRENCY", 2 if DEBUG else 8)
CELERY_WORKER_PREFETCH_MULTIPLIER = get_env_int("CELERY_WORKER_PREFETCH_MULTIPLIER", 1)
CELERY_WORKER_MAX_TASKS_PER_CHILD = get_env_int("CELERY_WORKER_MAX_TASKS_PER_CHILD", 1000)
CELERY_WORKER_MAX_MEMORY_PER_CHILD = get_env_int("CELERY_WORKER_MAX_MEMORY_PER_CHILD", 200000)

# Task timeouts
CELERY_TASK_SOFT_TIME_LIMIT = get_env_int("CELERY_TASK_SOFT_TIME_LIMIT", 300)
CELERY_TASK_TIME_LIMIT = get_env_int("CELERY_TASK_TIME_LIMIT", 600)

# Result backend
CELERY_RESULT_EXPIRES = get_env_int("CELERY_RESULT_EXPIRES", 3600 * 24)
CELERY_TASK_RESULT_EXPIRES = get_env_int("CELERY_TASK_RESULT_EXPIRES", 3600 * 24)

# Serialization
CELERY_TASK_SERIALIZER = get_env("CELERY_TASK_SERIALIZER", "json")
CELERY_RESULT_SERIALIZER = get_env("CELERY_RESULT_SERIALIZER", "json")
CELERY_ACCEPT_CONTENT = get_env_list("CELERY_ACCEPT_CONTENT", ["json"])

# Timezone
CELERY_TIMEZONE = get_env("CELERY_TIMEZONE", "UTC")
CELERY_ENABLE_UTC = get_env_bool("CELERY_ENABLE_UTC", True)