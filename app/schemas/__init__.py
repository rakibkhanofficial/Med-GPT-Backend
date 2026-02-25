"""
Pydantic schemas for request/response validation
"""
from app.schemas.auth import (
    UserRegister, UserLogin, GuestLogin, SocialLogin,
    RefreshToken, ForgotPassword, ResetPassword, LogoutRequest,
    AuthResponse, LoginResponse, GuestSessionResponse, UserResponse, TokenResponse
)
from app.schemas.user import (
    UpdateProfile, ChangePassword, UserPreferences,
    UserProfileResponse, UserStatsResponse
)
from app.schemas.session import (
    CreateSession, UpdateSession, SessionPreview,
    SessionDetail, SessionListResponse
)
from app.schemas.chat import (
    ChatMessage, FeedbackRequest, FileInfo as ChatFileInfo,
    MessageResponse, ChatHistoryResponse
)
from app.schemas.subscription import (
    Plan, PlanFeature, SubscribeRequest,
    SubscriptionResponse, InvoiceResponse
)
from app.schemas.file import (
    FileUploadResponse, FileMetadata, FileListResponse, 
    FileInfo, FileUploadRequest, FileDeleteResponse
)

__all__ = [
    # Auth schemas
    "UserRegister", "UserLogin", "GuestLogin", "SocialLogin",
    "RefreshToken", "ForgotPassword", "ResetPassword", "LogoutRequest",
    "AuthResponse", "LoginResponse", "GuestSessionResponse", "UserResponse", "TokenResponse",
    
    # User schemas
    "UpdateProfile", "ChangePassword", "UserPreferences",
    "UserProfileResponse", "UserStatsResponse",
    
    # Session schemas
    "CreateSession", "UpdateSession", "SessionPreview",
    "SessionDetail", "SessionListResponse",
    
    # Chat schemas
    "ChatMessage", "FeedbackRequest", "ChatFileInfo",
    "MessageResponse", "ChatHistoryResponse",
    
    # Subscription schemas
    "Plan", "PlanFeature", "SubscribeRequest",
    "SubscriptionResponse", "InvoiceResponse",
    
    # File schemas
    "FileUploadResponse", "FileMetadata", "FileListResponse",
    "FileInfo", "FileUploadRequest", "FileDeleteResponse"
]