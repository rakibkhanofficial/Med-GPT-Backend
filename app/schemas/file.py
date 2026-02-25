from pydantic import BaseModel, Field
from typing import Optional, List, Dict
from datetime import datetime

# Request Schemas
class FileUploadResponse(BaseModel):
    success: bool = True
    data: Dict[str, List[Dict]]

class FileMetadata(BaseModel):
    file_id: str
    filename: str
    original_name: str
    url: str
    thumbnail_url: Optional[str] = None
    size: int
    mime_type: str
    file_type: str
    metadata: Optional[Dict] = None
    session_id: Optional[str] = None
    user_id: Optional[str] = None
    uploaded_at: datetime
    expires_at: Optional[datetime] = None
    
    class Config:
        from_attributes = True

class FileListResponse(BaseModel):
    success: bool = True
    data: Dict[str, List[FileMetadata]]
    pagination: Optional[Dict] = None

class FileInfo(BaseModel):
    file_id: str
    name: str
    url: str
    type: str
    size: Optional[int] = None
    thumbnail_url: Optional[str] = None

class FileUploadRequest(BaseModel):
    session_id: Optional[str] = None
    is_temp: bool = False

class FileDeleteResponse(BaseModel):
    success: bool = True
    message: str