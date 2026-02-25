from pydantic import BaseModel, Field
from typing import Optional, List, Dict
from datetime import datetime

# Request Schemas
class CreateSession(BaseModel):
    name: Optional[str] = None
    type: str = "general"
    initial_message: Optional[str] = None

class UpdateSession(BaseModel):
    name: Optional[str] = None
    tags: Optional[List[str]] = None
    status: Optional[str] = None

# Response Schemas
class SessionPreview(BaseModel):
    session_id: str
    name: str
    type: str
    preview: Optional[str] = None
    created_at: datetime
    last_active: datetime
    message_count: int
    file_count: int
    status: str
    
    class Config:
        from_attributes = True

class SessionDetail(BaseModel):
    session_id: str
    name: str
    type: str
    created_at: datetime
    last_active: datetime
    message_count: int
    file_count: int
    status: str
    user_id: Optional[str] = None
    is_guest: bool
    metadata: Optional[Dict] = {}
    tags: Optional[List[str]] = []
    files: Optional[List[Dict]] = []
    
    class Config:
        from_attributes = True

class SessionListResponse(BaseModel):
    success: bool = True
    data: List[SessionPreview]
    pagination: Dict
    summary: Optional[Dict] = None