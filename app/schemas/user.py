from pydantic import BaseModel, EmailStr, Field
from typing import Optional, List, Dict
from datetime import datetime

# Request Schemas
class UpdateProfile(BaseModel):
    name: Optional[str] = Field(None, min_length=2, max_length=100)
    phone: Optional[str] = None
    email: Optional[EmailStr] = None

class ChangePassword(BaseModel):
    current_password: str
    new_password: str = Field(..., min_length=8)

class UserPreferences(BaseModel):
    theme: Optional[str] = "light"
    language: Optional[str] = "en"
    notifications: Optional[Dict] = {}
    privacy: Optional[Dict] = {}
    accessibility: Optional[Dict] = {}

# Response Schemas
class UserProfileResponse(BaseModel):
    id: str
    user_id: str
    name: str
    email: str
    image: Optional[str] = None
    phone: Optional[str] = None
    role: str
    is_verified: bool
    created_at: datetime
    last_active: Optional[datetime] = None
    subscription: Optional[Dict] = None
    preferences: Optional[Dict] = {}
    
    class Config:
        from_attributes = True

class UserStatsResponse(BaseModel):
    total_sessions: int
    total_messages: int
    total_files: int
    total_images: int
    total_reports: int
    usage_by_type: Dict
    last_7_days: Dict
    
    class Config:
        from_attributes = True