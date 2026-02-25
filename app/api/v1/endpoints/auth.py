from fastapi import APIRouter, Depends, HTTPException, status, Request
from sqlalchemy.orm import Session
from datetime import datetime, timedelta
import uuid

from app.core.database import get_db, get_redis
from app.core.security import (
    create_access_token, create_refresh_token, get_password_hash,
    verify_password, decode_token, generate_secure_token
)
from app.schemas.auth import (
    UserRegister, UserLogin, GuestLogin, SocialLogin,
    RefreshToken, ForgotPassword, ResetPassword, LogoutRequest,
    AuthResponse, LoginResponse, GuestSessionResponse
)
from app.models.user import User, UserRole, UserPlan
from app.models.session import Session as ChatSession
from app.services.auth_service import AuthService
from app.core.exceptions import AuthenticationError, NotFoundError

router = APIRouter(prefix="/auth", tags=["Authentication"])

@router.post("/register", response_model=AuthResponse, status_code=status.HTTP_201_CREATED)
async def register(
    request: UserRegister,
    db: Session = Depends(get_db)
):
    """Register a new user"""
    service = AuthService(db)
    result = await service.register(request)
    return AuthResponse(data=result, message="Registration successful. Please verify your email.")

@router.post("/login", response_model=LoginResponse)
async def login(
    request: UserLogin,
    db: Session = Depends(get_db),
    redis_client = Depends(get_redis)
):
    """Login user"""
    service = AuthService(db, redis_client)
    result = await service.login(request)
    return LoginResponse(data=result)

@router.post("/guest-login", response_model=GuestSessionResponse)
async def guest_login(
    request: GuestLogin,
    db: Session = Depends(get_db),
    redis_client = Depends(get_redis)
):
    """Create or continue guest session"""
    service = AuthService(db, redis_client)
    result = await service.guest_login(request)
    return GuestSessionResponse(**result)

@router.post("/refresh", response_model=AuthResponse)
async def refresh_token(
    request: RefreshToken,
    db: Session = Depends(get_db)
):
    """Refresh access token"""
    service = AuthService(db)
    result = await service.refresh_token(request.refresh_token)
    return AuthResponse(data=result)

@router.post("/logout", response_model=AuthResponse)
async def logout(
    request: LogoutRequest,
    db: Session = Depends(get_db),
    redis_client = Depends(get_redis)
):
    """Logout user"""
    service = AuthService(db, redis_client)
    await service.logout(request.refresh_token)
    return AuthResponse(message="Logged out successfully")

@router.post("/social-login", response_model=LoginResponse)
async def social_login(
    request: SocialLogin,
    db: Session = Depends(get_db)
):
    """Login with Google/Apple"""
    service = AuthService(db)
    result = await service.social_login(request)
    return LoginResponse(data=result)

@router.post("/forgot-password", response_model=AuthResponse)
async def forgot_password(
    request: ForgotPassword,
    db: Session = Depends(get_db)
):
    """Request password reset"""
    service = AuthService(db)
    await service.forgot_password(request.email)
    return AuthResponse(message="Password reset link sent to your email")

@router.post("/reset-password", response_model=AuthResponse)
async def reset_password(
    request: ResetPassword,
    db: Session = Depends(get_db)
):
    """Reset password with token"""
    service = AuthService(db)
    await service.reset_password(request.token, request.new_password)
    return AuthResponse(message="Password reset successful")

@router.post("/verify-email/{token}", response_model=AuthResponse)
async def verify_email(
    token: str,
    db: Session = Depends(get_db)
):
    """Verify email address"""
    service = AuthService(db)
    await service.verify_email(token)
    return AuthResponse(message="Email verified successfully")