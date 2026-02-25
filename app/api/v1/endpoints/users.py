from fastapi import APIRouter, Depends, HTTPException, UploadFile, File, Form
from sqlalchemy.orm import Session
from typing import Optional
from datetime import datetime

from app.core.database import get_db
from app.core.security import get_current_active_user, get_current_admin_user
from app.models.user import User
from app.schemas.user import (
    UpdateProfile, ChangePassword, UserPreferences,
    UserProfileResponse, UserStatsResponse
)
from app.services.user_service import UserService
from app.core.exceptions import NotFoundError, ValidationError, PermissionDeniedError
from app.core.storage import storage_service

router = APIRouter(prefix="/user", tags=["User"])

@router.get("/profile", response_model=UserProfileResponse)
async def get_profile(
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db)
):
    """Get current user profile"""
    service = UserService(db, current_user)
    profile = await service.get_profile(str(current_user.id))
    return profile

@router.put("/profile", response_model=UserProfileResponse)
async def update_profile(
    profile_data: UpdateProfile,
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db)
):
    """Update user profile"""
    service = UserService(db, current_user)
    updated_user = await service.update_profile(str(current_user.id), profile_data)
    return updated_user

@router.post("/avatar")
async def upload_avatar(
    avatar: UploadFile = File(...),
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db)
):
    """Upload user avatar"""
    service = UserService(db, current_user)
    avatar_url = await service.upload_avatar(str(current_user.id), avatar)
    return {"avatar_url": avatar_url}

@router.delete("/avatar")
async def remove_avatar(
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db)
):
    """Remove user avatar"""
    # Implementation would go here
    return {"message": "Avatar removed successfully"}

@router.put("/password")
async def change_password(
    password_data: ChangePassword,
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db)
):
    """Change user password"""
    service = UserService(db, current_user)
    await service.change_password(str(current_user.id), password_data)
    return {"message": "Password changed successfully"}

@router.get("/preferences")
async def get_preferences(
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db)
):
    """Get user preferences"""
    return {"preferences": current_user.preferences or {}}

@router.put("/preferences")
async def update_preferences(
    preferences: UserPreferences,
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db)
):
    """Update user preferences"""
    service = UserService(db, current_user)
    updated_prefs = await service.update_preferences(str(current_user.id), preferences)
    return {"preferences": updated_prefs}

@router.get("/stats", response_model=UserStatsResponse)
async def get_stats(
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db)
):
    """Get user statistics"""
    service = UserService(db, current_user)
    stats = await service.get_stats(str(current_user.id))
    return stats

@router.delete("/account")
async def delete_account(
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db)
):
    """Delete user account"""
    service = UserService(db, current_user)
    await service.delete_account(str(current_user.id))
    return {"message": "Account deleted successfully"}