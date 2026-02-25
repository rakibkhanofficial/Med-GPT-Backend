from fastapi import APIRouter, Depends, HTTPException, UploadFile, File, Query, Form
from fastapi.responses import FileResponse, StreamingResponse
from sqlalchemy.orm import Session
from typing import List, Optional
import os

from app.core.database import get_db
from app.core.security import get_current_user, get_current_active_user
from app.core.storage import storage_service
from app.models.user import User
from app.services.file_service import FileService
from app.schemas.file import FileUploadResponse, FileMetadata
from app.core.exceptions import NotFoundError

router = APIRouter(prefix="/files", tags=["Files"])

@router.post("/upload", response_model=FileUploadResponse)
async def upload_files(
    session_id: Optional[str] = Form(None),
    files: List[UploadFile] = File(...),
    is_temp: bool = Form(False),
    current_user: Optional[User] = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Upload one or more files"""
    service = FileService(db, storage_service, current_user)
    result = await service.upload_files(files, session_id, is_temp)
    return FileUploadResponse(data=result)

@router.get("/{file_id}", response_model=FileMetadata)
async def get_file_metadata(
    file_id: str,
    current_user: Optional[User] = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Get file metadata"""
    service = FileService(db, storage_service, current_user)
    file_info = await service.get_file_metadata(file_id)
    if not file_info:
        raise NotFoundError("File not found")
    return file_info

@router.delete("/{file_id}")
async def delete_file(
    file_id: str,
    current_user: Optional[User] = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Delete a file"""
    service = FileService(db, storage_service, current_user)
    await service.delete_file(file_id)
    return {"success": True, "message": "File deleted successfully"}

@router.get("/session/{session_id}")
async def list_session_files(
    session_id: str,
    page: int = Query(1, ge=1),
    limit: int = Query(20, ge=1, le=100),
    current_user: Optional[User] = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """List all files in a session"""
    service = FileService(db, storage_service, current_user)
    result = await service.list_session_files(session_id, page, limit)
    return {"success": True, "data": result}

@router.get("/download/{file_id}")
async def download_file(
    file_id: str,
    current_user: Optional[User] = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Download a file"""
    service = FileService(db, storage_service, current_user)
    file_path, filename = await service.get_file_path(file_id)
    
    if os.path.exists(file_path):
        return FileResponse(
            path=file_path,
            filename=filename,
            media_type='application/octet-stream'
        )
    raise NotFoundError("File not found")