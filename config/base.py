"""
Base configuration for all environments
"""
import os
from pathlib import Path

# Base paths
BASE_DIR = Path(__file__).parent.parent
LOGS_DIR = BASE_DIR / "logs"
UPLOADS_DIR = BASE_DIR / "uploads"

# Ensure directories exist
LOGS_DIR.mkdir(exist_ok=True)
UPLOADS_DIR.mkdir(exist_ok=True)

class BaseConfig:
    """Base configuration class"""
    
    # Project info
    PROJECT_NAME = "MedGPT"
    VERSION = "1.0.0"
    
    # Paths
    BASE_DIR = BASE_DIR
    LOGS_DIR = LOGS_DIR
    UPLOADS_DIR = UPLOADS_DIR
    
    # Logging
    LOG_LEVEL = "INFO"
    LOG_FORMAT = "%(asctime)s - %(name)s - %(levelname)s - %(message)s"
    
    # Celery
    CELERY_BROKER_URL = os.getenv("REDIS_URL", "redis://localhost:6379/1")
    CELERY_RESULT_BACKEND = os.getenv("REDIS_URL", "redis://localhost:6379/2")
    
    # File uploads
    MAX_CONTENT_LENGTH = 100 * 1024 * 1024  # 100MB
    ALLOWED_EXTENSIONS = {'.jpg', '.jpeg', '.png', '.gif', '.pdf', '.dcm'}