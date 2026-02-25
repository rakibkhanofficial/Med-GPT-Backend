"""
API endpoint modules
"""
# Import modules but not their contents
from app.api.v1.endpoints import auth
from app.api.v1.endpoints import users
from app.api.v1.endpoints import sessions
from app.api.v1.endpoints import chat
from app.api.v1.endpoints import medical
from app.api.v1.endpoints import files
from app.api.v1.endpoints import subscription
from app.api.v1.endpoints import admin

__all__ = [
    "auth", 
    "users", 
    "sessions", 
    "chat",
    "medical", 
    "files", 
    "subscription", 
    "admin"
]