"""
Session management service
"""
from sqlalchemy.orm import Session
from sqlalchemy import desc
from datetime import datetime, timedelta
from typing import Optional, List, Dict, Any
import uuid

from app.models.user import User
from app.models.session import Session as ChatSession
from app.models.message import Message
from app.schemas.session import CreateSession, UpdateSession
from app.core.exceptions import NotFoundError, PermissionDeniedError
from app.core.config import settings

import logging
logger = logging.getLogger(__name__)

class SessionService:
    def __init__(self, db: Session, current_user: Optional[User] = None):
        self.db = db
        self.current_user = current_user
    
    async def create_session(self, session_data: CreateSession) -> Dict[str, Any]:
        """Create a new chat session"""
        session_id = f"sess_{uuid.uuid4().hex[:12]}"
        
        # Create session
        session = ChatSession(
            id=uuid.uuid4(),
            session_id=session_id,
            user_id=self.current_user.id if self.current_user else None,
            name=session_data.name or "New Chat",
            type=session_data.type or "general",
            status="active",
            is_guest=not self.current_user,
            created_at=datetime.utcnow(),
            last_active=datetime.utcnow(),
            expires_at=datetime.utcnow() + timedelta(days=7) if not self.current_user else None
        )
        
        self.db.add(session)
        self.db.commit()
        self.db.refresh(session)
        
        # Add initial message if provided
        if session_data.initial_message:
            message = Message(
                id=uuid.uuid4(),
                message_id=f"msg_{uuid.uuid4().hex[:12]}",
                session_id=session.id,
                user_id=self.current_user.id if self.current_user else None,
                role="user",
                content=session_data.initial_message,
                task_type=session_data.type,
                created_at=datetime.utcnow()
            )
            self.db.add(message)
            self.db.commit()
            
            session.message_count = 1
            self.db.commit()
        
        logger.info(f"Session created: {session_id}")
        
        return {
            "session": {
                "session_id": session.session_id,
                "name": session.name,
                "type": session.type,
                "created_at": session.created_at.isoformat(),
                "last_active": session.last_active.isoformat(),
                "message_count": session.message_count,
                "file_count": session.file_count,
                "status": session.status,
                "user_id": str(session.user_id) if session.user_id else None,
                "is_guest": session.is_guest
            }
        }
    
    async def list_sessions(
        self, 
        page: int = 1, 
        limit: int = 20, 
        type: Optional[str] = None,
        status: str = "active",
        search: Optional[str] = None
    ) -> Dict[str, Any]:
        """List sessions for the current user"""
        query = self.db.query(ChatSession)
        
        # Filter by user or guest
        if self.current_user:
            query = query.filter(ChatSession.user_id == self.current_user.id)
        else:
            # For guest, we need a different approach - this would need session tracking
            # For now, return empty for guests
            return {
                "sessions": [],
                "pagination": {
                    "page": page,
                    "limit": limit,
                    "total": 0,
                    "pages": 0,
                    "has_next": False,
                    "has_prev": False
                },
                "summary": {
                    "total_active": 0,
                    "total_archived": 0,
                    "total_messages": 0,
                    "total_files": 0
                }
            }
        
        # Apply filters
        if type:
            query = query.filter(ChatSession.type == type)
        
        if status:
            query = query.filter(ChatSession.status == status)
        
        if search:
            query = query.filter(ChatSession.name.ilike(f"%{search}%"))
        
        # Get total count
        total = query.count()
        
        # Get paginated results
        sessions = query.order_by(desc(ChatSession.last_active)).offset((page - 1) * limit).limit(limit).all()
        
        # Get first message preview for each session
        sessions_data = []
        for session in sessions:
            # Get first user message
            first_message = self.db.query(Message).filter(
                Message.session_id == session.id,
                Message.role == "user"
            ).order_by(Message.created_at).first()
            
            preview = first_message.content[:50] + "..." if first_message and len(first_message.content) > 50 else (first_message.content if first_message else None)
            
            sessions_data.append({
                "session_id": session.session_id,
                "name": session.name,
                "type": session.type,
                "preview": preview,
                "created_at": session.created_at.isoformat(),
                "last_active": session.last_active.isoformat(),
                "message_count": session.message_count,
                "file_count": session.file_count,
                "status": session.status
            })
        
        # Get summary stats
        active_count = self.db.query(ChatSession).filter(
            ChatSession.user_id == self.current_user.id,
            ChatSession.status == "active"
        ).count()
        
        archived_count = self.db.query(ChatSession).filter(
            ChatSession.user_id == self.current_user.id,
            ChatSession.status == "archived"
        ).count()
        
        total_messages = self.db.query(Message).join(
            ChatSession, Message.session_id == ChatSession.id
        ).filter(
            ChatSession.user_id == self.current_user.id
        ).count()
        
        total_files = 0  # You can implement file count if needed
        
        return {
            "sessions": sessions_data,
            "pagination": {
                "page": page,
                "limit": limit,
                "total": total,
                "pages": (total + limit - 1) // limit,
                "has_next": page * limit < total,
                "has_prev": page > 1
            },
            "summary": {
                "total_active": active_count,
                "total_archived": archived_count,
                "total_messages": total_messages,
                "total_files": total_files
            }
        }
    
    async def get_session(self, session_id: str) -> Optional[Dict]:
        """Get session details"""
        session = self.db.query(ChatSession).filter(
            ChatSession.session_id == session_id
        ).first()
        
        if not session:
            raise NotFoundError("Session not found")
        
        # Check permission
        if session.user_id and self.current_user and session.user_id != self.current_user.id:
            raise PermissionDeniedError("You don't have access to this session")
        
        # Get files for this session
        from app.models.file import File
        files = self.db.query(File).filter(
            File.session_id == session.id
        ).all()
        
        return {
            "session_id": session.session_id,
            "name": session.name,
            "type": session.type,
            "created_at": session.created_at.isoformat(),
            "last_active": session.last_active.isoformat(),
            "message_count": session.message_count,
            "file_count": session.file_count,
            "status": session.status,
            "user_id": str(session.user_id) if session.user_id else None,
            "is_guest": session.is_guest,
            "metadata": session.metadata,
            "tags": session.tags,
            "files": [
                {
                    "file_id": f.file_id,
                    "name": f.original_name,
                    "url": f.file_url,
                    "type": f.file_type,
                    "size": f.file_size,
                    "uploaded_at": f.created_at.isoformat()
                }
                for f in files
            ] if files else []
        }
    
    async def update_session(self, session_id: str, session_data: UpdateSession) -> Dict:
        """Update session"""
        session = self.db.query(ChatSession).filter(
            ChatSession.session_id == session_id
        ).first()
        
        if not session:
            raise NotFoundError("Session not found")
        
        # Check permission
        if session.user_id and self.current_user and session.user_id != self.current_user.id:
            raise PermissionDeniedError("You don't have permission to update this session")
        
        # Update fields
        if session_data.name:
            session.name = session_data.name
        
        if session_data.tags:
            session.tags = session_data.tags
        
        if session_data.status:
            session.status = session_data.status
        
        session.updated_at = datetime.utcnow()
        self.db.commit()
        self.db.refresh(session)
        
        logger.info(f"Session updated: {session_id}")
        
        return {
            "session_id": session.session_id,
            "name": session.name,
            "tags": session.tags,
            "status": session.status,
            "updated_at": session.updated_at.isoformat()
        }
    
    async def delete_session(self, session_id: str) -> bool:
        """Delete a session"""
        session = self.db.query(ChatSession).filter(
            ChatSession.session_id == session_id
        ).first()
        
        if not session:
            raise NotFoundError("Session not found")
        
        # Check permission
        if session.user_id and self.current_user and session.user_id != self.current_user.id:
            raise PermissionDeniedError("You don't have permission to delete this session")
        
        # Delete all messages first (cascade should handle this, but just to be safe)
        self.db.query(Message).filter(Message.session_id == session.id).delete()
        
        # Delete the session
        self.db.delete(session)
        self.db.commit()
        
        logger.info(f"Session deleted: {session_id}")
        return True
    
    async def archive_session(self, session_id: str) -> bool:
        """Archive a session"""
        session = self.db.query(ChatSession).filter(
            ChatSession.session_id == session_id
        ).first()
        
        if not session:
            raise NotFoundError("Session not found")
        
        # Check permission
        if session.user_id and self.current_user and session.user_id != self.current_user.id:
            raise PermissionDeniedError("You don't have permission to archive this session")
        
        session.status = "archived"
        session.updated_at = datetime.utcnow()
        self.db.commit()
        
        logger.info(f"Session archived: {session_id}")
        return True
    
    async def restore_session(self, session_id: str) -> bool:
        """Restore an archived session"""
        session = self.db.query(ChatSession).filter(
            ChatSession.session_id == session_id
        ).first()
        
        if not session:
            raise NotFoundError("Session not found")
        
        # Check permission
        if session.user_id and self.current_user and session.user_id != self.current_user.id:
            raise PermissionDeniedError("You don't have permission to restore this session")
        
        session.status = "active"
        session.updated_at = datetime.utcnow()
        self.db.commit()
        
        logger.info(f"Session restored: {session_id}")
        return True
    
    async def list_archived_sessions(self, page: int = 1, limit: int = 20) -> Dict:
        """List archived sessions"""
        if not self.current_user:
            return {
                "sessions": [],
                "pagination": {
                    "page": page,
                    "limit": limit,
                    "total": 0,
                    "pages": 0
                }
            }
        
        query = self.db.query(ChatSession).filter(
            ChatSession.user_id == self.current_user.id,
            ChatSession.status == "archived"
        )
        
        total = query.count()
        sessions = query.order_by(desc(ChatSession.updated_at)).offset((page - 1) * limit).limit(limit).all()
        
        return {
            "sessions": [
                {
                    "session_id": s.session_id,
                    "name": s.name,
                    "type": s.type,
                    "created_at": s.created_at.isoformat(),
                    "last_active": s.last_active.isoformat(),
                    "message_count": s.message_count,
                    "file_count": s.file_count,
                    "status": s.status
                }
                for s in sessions
            ],
            "pagination": {
                "page": page,
                "limit": limit,
                "total": total,
                "pages": (total + limit - 1) // limit
            }
        }