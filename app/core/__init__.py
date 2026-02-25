"""
Core module containing configuration, security, database, and storage utilities
"""
# Import only what's absolutely necessary
from app.core.config import settings

# Don't import other modules here to avoid circular imports
# Import them directly where needed

__all__ = [
    "settings",
]