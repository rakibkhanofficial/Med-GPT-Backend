from sqlalchemy.orm import Session
from datetime import datetime
from typing import AsyncGenerator, Optional, List, Dict, Any
from fastapi import UploadFile
import asyncio

from app.models.user import User
from app.services.chat_service import ChatService
from app.services.gemini_service import GeminiService
from app.core.exceptions import ValidationError

class MedicalService(ChatService):
    def __init__(self, db: Session, redis_client=None, current_user: Optional[User] = None):
        super().__init__(db, redis_client, current_user)
        self.gemini_service = GeminiService()
    
    async def analyze_medical_images(
        self,
        session_id: str,
        message: str,
        files: List[UploadFile],
        image_type: str
    ) -> AsyncGenerator[Dict[str, Any], None]:
        """Analyze medical images (X-rays, CT scans, MRIs, etc.)"""
        
        # Validate files
        if not files:
            raise ValidationError("At least one image file is required")
        
        # Validate image types
        for file in files:
            if not file.content_type.startswith('image/'):
                raise ValidationError(f"File {file.filename} is not an image")
        
        session = await self._verify_session_access(session_id)
        
        # Upload files
        file_data = []
        if files:
            upload_result = await self.file_service.upload_files(files, session_id)
            file_data = upload_result.get("files", [])
        
        # Save user message
        user_message = await self._save_message(
            session_id=session.id,
            role="user",
            content=message,
            task_type="medical_imaging",
            files=file_data
        )
        
        yield {
            "type": "start",
            "message_id": str(user_message.id),
            "timestamp": user_message.created_at.isoformat(),
            "files": file_data
        }
        
        # System prompt for medical imaging
        system_prompt = f"""You are a medical AI assistant specialized in medical image analysis.
Analyze the provided {image_type} images.
Identify anatomical structures, describe any visible abnormalities or findings.
Explain observations in medical terms for doctors and medical students.
Always state that image analysis is for educational purposes and cannot replace professional radiological interpretation."""
        
        # Get conversation history
        history = await self._get_conversation_history(session_id, limit=5)
        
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
            task_type="medical_imaging"
        )
        
        # Update session
        session.message_count += 1
        session.file_count += len(file_data)
        session.last_active = datetime.utcnow()
        self.db.commit()
        
        yield {
            "type": "complete",
            "message_id": str(assistant_message.id),
            "content": ai_response,
            "tokens": len(ai_response.split()),
            "saved": True,
            "timestamp": assistant_message.created_at.isoformat()
        }
    
    async def analyze_medical_report(
        self,
        session_id: str,
        message: str,
        files: List[UploadFile],
        report_type: str
    ) -> AsyncGenerator[Dict[str, Any], None]:
        """Analyze medical reports (PDFs, lab results)"""
        
        # Similar implementation to analyze_medical_images
        # with different system prompt
        pass
    
    async def analyze_prescription(
        self,
        session_id: str,
        message: str,
        files: List[UploadFile]
    ) -> AsyncGenerator[Dict[str, Any], None]:
        """Analyze prescription images"""
        
        # Similar implementation with prescription-specific prompt
        pass
    
    async def analyze_case_study(
        self,
        session_id: str,
        message: str,
        files: List[UploadFile]
    ) -> AsyncGenerator[Dict[str, Any], None]:
        """Analyze medical case studies with multiple files"""
        
        # Implementation for case study analysis
        pass
    
    async def find_doctors(
        self,
        session_id: str,
        message: str,
        location: Optional[str],
        specialty: Optional[str]
    ) -> AsyncGenerator[Dict[str, Any], None]:
        """Find doctors and hospitals"""
        
        # Implementation with web search for doctor information
        pass