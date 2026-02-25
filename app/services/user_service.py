"""
User management service
"""
from sqlalchemy.orm import Session
from datetime import datetime
from typing import Optional, Dict, Any
import uuid

from app.models.user import User
from app.schemas.user import UpdateProfile, ChangePassword, UserPreferences
from app.core.security import get_password_hash, verify_password
from app.core.exceptions import NotFoundError, ValidationError
from app.core.storage import storage_service
from app.services.file_service import FileService

class UserService:
    def __init__(self, db: Session, current_user: Optional[User] = None):
        self.db = db
        self.current_user = current_user
    
    async def get_profile(self, user_id: str) -> User:
        """Get user profile"""
        user = self.db.query(User).filter(User.id == user_id).first()
        if not user:
            raise NotFoundError("User not found")
        return user
    
    async def update_profile(self, user_id: str, data: UpdateProfile) -> User:
        """Update user profile"""
        user = await self.get_profile(user_id)
        
        if data.name:
            user.name = data.name
        if data.phone:
            user.phone = data.phone
        if data.email and data.email != user.email:
            # Check if email is taken
            existing = self.db.query(User).filter(
                User.email == data.email,
                User.id != user_id
            ).first()
            if existing:
                raise ValidationError("Email already taken")
            
            user.email = data.email
            user.is_verified = False
        
        user.updated_at = datetime.utcnow()
        self.db.commit()
        self.db.refresh(user)
        
        return user
    
    async def change_password(self, user_id: str, data: ChangePassword) -> bool:
        """Change user password"""
        user = await self.get_profile(user_id)
        
        if not verify_password(data.current_password, user.password_hash):
            raise ValidationError("Current password is incorrect")
        
        user.password_hash = get_password_hash(data.new_password)
        user.updated_at = datetime.utcnow()
        self.db.commit()
        
        return True
    
    async def update_preferences(
        self,
        user_id: str,
        preferences: UserPreferences
    ) -> Dict:
        """Update user preferences"""
        user = await self.get_profile(user_id)
        
        # Merge with existing preferences
        current = user.preferences or {}
        current.update(preferences.dict(exclude_unset=True))
        
        user.preferences = current
        self.db.commit()
        
        return user.preferences
    
    async def upload_avatar(self, user_id: str, file) -> str:
        """Upload user avatar"""
        user = await self.get_profile(user_id)
        
        # Save file
        file_service = FileService(self.db, storage_service, self.current_user)
        file_path, file_url, _ = await file_service.save_uploaded_file(
            file,
            user_id=user_id,
            is_temp=False
        )
        
        # Delete old avatar if exists
        if user.image:
            old_path = user.image.replace("/uploads/", "")
            await storage_service.delete_file(old_path)
        
        # Update user
        user.image = file_url
        self.db.commit()
        
        return file_url
    
    async def get_stats(self, user_id: str) -> Dict[str, Any]:
        """Get user statistics"""
        user = await self.get_profile(user_id)
        
        from datetime import datetime, timedelta
        from app.models.session import Session
        from app.models.message import Message
        from app.models.file import File
        
        # Get last 7 days stats
        week_ago = datetime.utcnow() - timedelta(days=7)
        
        sessions_last_week = self.db.query(Session).filter(
            Session.user_id == user_id,
            Session.created_at >= week_ago
        ).count()
        
        messages_last_week = self.db.query(Message).join(
            Session, Message.session_id == Session.id
        ).filter(
            Session.user_id == user_id,
            Message.created_at >= week_ago
        ).count()
        
        files_last_week = self.db.query(File).filter(
            File.user_id == user_id,
            File.created_at >= week_ago
        ).count()
        
        # Usage by type
        usage_by_type = self.db.query(
            Message.task_type,
            Message.task_type.count()
        ).join(
            Session, Message.session_id == Session.id
        ).filter(
            Session.user_id == user_id
        ).group_by(Message.task_type).all()
        
        return {
            "total_sessions": user.total_sessions,
            "total_messages": user.total_messages,
            "total_files": user.total_files,
            "total_images": self.db.query(File).filter(
                File.user_id == user_id,
                File.file_type == "image"
            ).count(),
            "total_reports": self.db.query(File).filter(
                File.user_id == user_id,
                File.file_type == "pdf"
            ).count(),
            "usage_by_type": dict(usage_by_type),
            "last_7_days": {
                "sessions": sessions_last_week,
                "messages": messages_last_week,
                "files": files_last_week
            }
        }
    
    async def delete_account(self, user_id: str) -> bool:
        """Delete user account"""
        user = await self.get_profile(user_id)
        
        # Soft delete - mark as inactive
        user.is_active = False
        user.email = f"deleted_{user_id}@deleted.medgpt.com"
        self.db.commit()
        
        return True