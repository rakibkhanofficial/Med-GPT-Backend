from pydantic import BaseModel, EmailStr, Field, validator
from typing import Optional
from datetime import datetime
import re

# Request Schemas
class UserRegister(BaseModel):
    name: str = Field(..., min_length=2, max_length=100)
    email: EmailStr
    password: str = Field(..., min_length=8)
    phone: Optional[str] = None
    accept_terms: bool = True
    
    @validator('password')
    def validate_password(cls, v):
        if not re.search(r'[A-Z]', v):
            raise ValueError('Password must contain at least one uppercase letter')
        if not re.search(r'[a-z]', v):
            raise ValueError('Password must contain at least one lowercase letter')
        if not re.search(r'[0-9]', v):
            raise ValueError('Password must contain at least one number')
        if not re.search(r'[!@#$%^&*(),.?":{}|<>]', v):
            raise ValueError('Password must contain at least one special character')
        return v
    
    @validator('phone')
    def validate_phone(cls, v):
        if v:
            # Bangladesh phone number validation
            pattern = r'^\+?8801[3-9]\d{8}$'
            if not re.match(pattern, v):
                raise ValueError('Invalid Bangladesh phone number format')
        return v

class UserLogin(BaseModel):
    email: EmailStr
    password: str

class GuestLogin(BaseModel):
    session_id: Optional[str] = None

class SocialLogin(BaseModel):
    provider: str  # google, apple
    token: str
    user_data: Optional[dict] = None

class RefreshToken(BaseModel):
    refresh_token: str

class ForgotPassword(BaseModel):
    email: EmailStr

class ResetPassword(BaseModel):
    token: str
    new_password: str = Field(..., min_length=8)
    
    @validator('new_password')
    def validate_password(cls, v):
        if not re.search(r'[A-Z]', v):
            raise ValueError('Password must contain at least one uppercase letter')
        if not re.search(r'[a-z]', v):
            raise ValueError('Password must contain at least one lowercase letter')
        if not re.search(r'[0-9]', v):
            raise ValueError('Password must contain at least one number')
        return v

class LogoutRequest(BaseModel):
    refresh_token: Optional[str] = None

# Response Schemas
class UserResponse(BaseModel):
    id: str
    user_id: str
    name: str
    email: str
    image: Optional[str] = None
    phone: Optional[str] = None
    role: str
    is_verified: bool
    subscription: Optional[dict] = None
    
    class Config:
        from_attributes = True

class TokenResponse(BaseModel):
    access_token: str
    refresh_token: Optional[str] = None
    access_expires_in: datetime
    refresh_expires_in: Optional[datetime] = None
    expires: Optional[datetime] = None

class AuthResponse(BaseModel):
    success: bool = True
    data: dict
    message: Optional[str] = None

class LoginResponse(BaseModel):
    success: bool = True
    data: dict

class GuestSessionResponse(BaseModel):
    session_id: str
    created_at: datetime
    expires_at: datetime
    message_count: int = 0
    is_guest: bool = True