from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session
from typing import Optional, List
from datetime import datetime

from app.core.database import get_db
from app.core.security import get_current_user, get_current_active_user
from app.models.user import User
from app.schemas.session import (
    CreateSession, UpdateSession, SessionDetail,
    SessionListResponse, SessionPreview
)
from app.services.session_service import SessionService
from app.core.exceptions import NotFoundError

router = APIRouter(prefix="/sessions", tags=["Sessions"])

@router.post("", response_model=SessionDetail, status_code=201)
async def create_session(
    session_data: CreateSession,
    current_user: Optional[User] = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Create a new chat session"""
    service = SessionService(db, current_user)
    session = await service.create_session(session_data)
    return session

@router.get("", response_model=SessionListResponse)
async def list_sessions(
    page: int = Query(1, ge=1),
    limit: int = Query(20, ge=1, le=100),
    type: Optional[str] = None,
    status: str = "active",
    search: Optional[str] = None,
    current_user: Optional[User] = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """List all sessions for the current user"""
    service = SessionService(db, current_user)
    result = await service.list_sessions(page, limit, type, status, search)
    return SessionListResponse(**result)

@router.get("/{session_id}", response_model=SessionDetail)
async def get_session(
    session_id: str,
    current_user: Optional[User] = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Get session details"""
    service = SessionService(db, current_user)
    session = await service.get_session(session_id)
    if not session:
        raise NotFoundError("Session not found")
    return session

@router.put("/{session_id}", response_model=SessionDetail)
async def update_session(
    session_id: str,
    session_data: UpdateSession,
    current_user: Optional[User] = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Update session"""
    service = SessionService(db, current_user)
    session = await service.update_session(session_id, session_data)
    return session

@router.delete("/{session_id}")
async def delete_session(
    session_id: str,
    current_user: Optional[User] = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Delete a session"""
    service = SessionService(db, current_user)
    await service.delete_session(session_id)
    return {"success": True, "message": "Session deleted successfully"}

@router.post("/{session_id}/archive")
async def archive_session(
    session_id: str,
    current_user: Optional[User] = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Archive a session"""
    service = SessionService(db, current_user)
    await service.archive_session(session_id)
    return {"success": True, "message": "Session archived successfully"}

@router.post("/{session_id}/restore")
async def restore_session(
    session_id: str,
    current_user: Optional[User] = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Restore an archived session"""
    service = SessionService(db, current_user)
    await service.restore_session(session_id)
    return {"success": True, "message": "Session restored successfully"}

@router.get("/archived/list")
async def list_archived_sessions(
    page: int = Query(1, ge=1),
    limit: int = Query(20, ge=1, le=100),
    current_user: Optional[User] = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """List archived sessions"""
    service = SessionService(db, current_user)
    result = await service.list_archived_sessions(page, limit)
    return {"success": True, "data": result}