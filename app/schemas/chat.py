from pydantic import BaseModel, Field, validator
from typing import Optional, List, Dict
from datetime import datetime

# Request Schemas
class ChatMessage(BaseModel):
    session_id: str
    message: str
    task_type: str = "general"

class FeedbackRequest(BaseModel):
    message_id: str
    rating: int = Field(..., ge=1, le=5)
    feedback: Optional[str] = None
    tags: Optional[List[str]] = []

# Response Schemas
class FileInfo(BaseModel):
    file_id: str
    name: str
    url: str
    type: str
    size: Optional[int] = None

class MessageResponse(BaseModel):
    id: str
    role: str
    content: str
    files: Optional[List[FileInfo]] = []
    task_type: Optional[str] = None
    timestamp: datetime
    status: str = "delivered"
    tokens: Optional[int] = None
    processing_time: Optional[int] = None
    sources: Optional[Dict] = None

class ChatHistoryResponse(BaseModel):
    success: bool = True
    data: Dict