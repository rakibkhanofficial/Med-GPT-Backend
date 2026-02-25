from sqlalchemy.orm import Session
from datetime import datetime
import uuid
import json
from typing import AsyncGenerator, Optional, List, Dict, Any
from fastapi import UploadFile

from app.models.user import User
from app.models.session import Session as ChatSession
from app.models.message import Message
from app.models.feedback import Feedback
from app.services.file_service import FileService
from app.services.gemini_service import GeminiService
from app.services.rag_service import RAGService
from app.core.storage import storage_service
from app.core.exceptions import NotFoundError, PermissionDeniedError

class ChatService:
    def __init__(self, db: Session, redis_client=None, current_user: Optional[User] = None):
        self.db = db
        self.redis = redis_client
        self.current_user = current_user
        self.gemini_service = GeminiService()
        self.rag_service = RAGService(db)
        self.file_service = FileService(db, storage_service, current_user)
    
    async def process_general_chat(
        self,
        session_id: str,
        message: str,
        task_type: str,
        files: Optional[List[UploadFile]] = None
    ) -> AsyncGenerator[Dict[str, Any], None]:
        """Process general chat with AI response"""
        
        # Verify session access
        session = await self._verify_session_access(session_id)
        
        # Upload files if any
        file_data = []
        if files:
            upload_result = await self.file_service.upload_files(files, session_id)
            file_data = upload_result.get("files", [])
        
        # Save user message
        user_message = await self._save_message(
            session_id=session.id,
            role="user",
            content=message,
            task_type=task_type,
            files=file_data
        )
        
        yield {
            "type": "start",
            "message_id": str(user_message.id),
            "timestamp": user_message.created_at.isoformat(),
            "files": file_data
        }
        
        # Get conversation history for context
        history = await self._get_conversation_history(session_id, limit=10)
        
        # Generate AI response
        system_prompt = """You are MedGPT, a helpful medical AI assistant. You can answer general medical questions, but when users ask specific questions that would be better handled by specialized tools, you should guide them appropriately.

When responding:
1. For general medical questions, answer them directly and helpfully
2. If the question is about medical imaging, suggest using the Medical Image Analysis tab
3. For medical reports, suggest using the Medicine Report Analysis tab
4. For prescriptions, suggest using the Prescription Management tab
5. For finding doctors, suggest using the Doctor & Hospital Finder tab
6. For drug information, suggest using the Medicine Hub tab
7. For case studies, suggest using the Medical Case Studies tab

Always be polite, informative, and guide users to the right specialized tool when appropriate."""
        
        # Stream AI response
        ai_response = ""
        async for chunk in self.gemini_service.stream_response(
            message,
            history,
            system_prompt,
            files=file_data
        ):
            ai_response += chunk
            yield {
                "type": "chunk",
                "content": chunk,
                "done": False,
                "message_id": str(user_message.id)
            }
        
        # Save AI response
        assistant_message = await self._save_message(
            session_id=session.id,
            role="assistant",
            content=ai_response,
            task_type=task_type,
            tokens=len(ai_response.split()),  # Approximate token count
            processing_time=0  # Calculate actual time
        )
        
        # Update session
        session.message_count += 1
        session.last_active = datetime.utcnow()
        self.db.commit()
        
        yield {
            "type": "complete",
            "message_id": str(assistant_message.id),
            "content": ai_response,
            "tokens": len(ai_response.split()),
            "processing_time": 0,
            "saved": True,
            "timestamp": assistant_message.created_at.isoformat()
        }
    
    async def process_drug_info(
        self,
        session_id: str,
        message: str,
        task_type: str,
        files: Optional[List[UploadFile]] = None
    ) -> AsyncGenerator[Dict[str, Any], None]:
        """Process drug information query with RAG and web search"""
        
        session = await self._verify_session_access(session_id)
        
        # Save user message
        user_message = await self._save_message(
            session_id=session.id,
            role="user",
            content=message,
            task_type="drug_info"
        )
        
        yield {
            "type": "start",
            "message_id": str(user_message.id),
            "timestamp": user_message.created_at.isoformat()
        }
        
        # Get drug information using RAG
        async for event in self.rag_service.get_drug_info(session_id, message):
            yield event
        
        # Get the final response from RAG service
        # This is simplified - in real implementation, you'd collect the full response
        
        # Save AI response
        # assistant_message = await self._save_message(...)
        
        # yield final complete event
    
    async def get_history(
        self,
        session_id: str,
        page: int = 1,
        limit: int = 50,
        before: Optional[str] = None
    ) -> Dict[str, Any]:
        """Get paginated chat history for a session"""
        
        session = await self._verify_session_access(session_id)
        
        query = self.db.query(Message).filter(
            Message.session_id == session.id
        ).order_by(Message.created_at.desc())
        
        if before:
            query = query.filter(Message.created_at < before)
        
        total = query.count()
        messages = query.offset((page - 1) * limit).limit(limit).all()
        
        return {
            "session_id": session_id,
            "messages": [self._message_to_dict(msg) for msg in reversed(messages)],
            "pagination": {
                "page": page,
                "limit": limit,
                "total": total,
                "has_more": total > page * limit
            }
        }
    
    async def delete_message(self, message_id: str):
        """Delete a message"""
        message = self.db.query(Message).filter(Message.message_id == message_id).first()
        
        if not message:
            raise NotFoundError("Message not found")
        
        # Check permission
        if self.current_user and message.session.user_id != self.current_user.id:
            raise PermissionDeniedError("Cannot delete this message")
        
        # Soft delete
        message.status = "deleted"
        self.db.commit()
    
    async def edit_message(self, message_id: str, content: str) -> Dict[str, Any]:
        """Edit a message"""
        message = self.db.query(Message).filter(Message.message_id == message_id).first()
        
        if not message:
            raise NotFoundError("Message not found")
        
        # Check permission
        if self.current_user and message.session.user_id != self.current_user.id:
            raise PermissionDeniedError("Cannot edit this message")
        
        # Can only edit user messages
        if message.role != "user":
            raise PermissionDeniedError("Can only edit user messages")
        
        message.content = content
        message.is_edited = True
        message.updated_at = datetime.utcnow()
        self.db.commit()
        
        return self._message_to_dict(message)
    
    async def submit_feedback(self, feedback_data):
        """Submit feedback on a response"""
        feedback = Feedback(
            id=uuid.uuid4(),
            user_id=self.current_user.id if self.current_user else None,
            message_id=feedback_data.message_id,
            rating=feedback_data.rating,
            feedback_text=feedback_data.feedback,
            tags=feedback_data.tags,
            created_at=datetime.utcnow()
        )
        
        self.db.add(feedback)
        self.db.commit()
    
    async def _verify_session_access(self, session_id: str) -> ChatSession:
        """Verify user has access to session"""
        session = self.db.query(ChatSession).filter(
            ChatSession.session_id == session_id
        ).first()
        
        if not session:
            raise NotFoundError("Session not found")
        
        # Check access
        if session.user_id and self.current_user:
            if session.user_id != self.current_user.id:
                raise PermissionDeniedError("No access to this session")
        elif session.user_id and not self.current_user:
            raise PermissionDeniedError("Authentication required for this session")
        
        return session
    
    async def _save_message(
        self,
        session_id: uuid.UUID,
        role: str,
        content: str,
        task_type: Optional[str] = None,
        files: Optional[List] = None,
        tokens: Optional[int] = None,
        processing_time: Optional[int] = None
    ) -> Message:
        """Save message to database"""
        message_id = f"msg_{uuid.uuid4().hex[:12]}"
        
        message = Message(
            id=uuid.uuid4(),
            message_id=message_id,
            session_id=session_id,
            user_id=self.current_user.id if self.current_user else None,
            role=role,
            content=content,
            task_type=task_type,
            files=files or [],
            tokens=tokens,
            processing_time=processing_time,
            created_at=datetime.utcnow()
        )
        
        self.db.add(message)
        self.db.commit()
        self.db.refresh(message)
        
        return message
    
    async def _get_conversation_history(
        self,
        session_id: str,
        limit: int = 10
    ) -> List[Dict[str, Any]]:
        """Get conversation history for context"""
        session = self.db.query(ChatSession).filter(
            ChatSession.session_id == session_id
        ).first()
        
        if not session:
            return []
        
        messages = self.db.query(Message).filter(
            Message.session_id == session.id
        ).order_by(Message.created_at.desc()).limit(limit).all()
        
        return [
            {
                "role": msg.role,
                "content": msg.content,
                "files": msg.files
            }
            for msg in reversed(messages)
        ]
    
    def _message_to_dict(self, message: Message) -> Dict[str, Any]:
        """Convert message model to dictionary"""
        return {
            "id": message.message_id,
            "role": message.role,
            "content": message.content,
            "files": message.files,
            "task_type": message.task_type,
            "timestamp": message.created_at.isoformat(),
            "status": message.status,
            "tokens": message.tokens,
            "processing_time": message.processing_time
        }