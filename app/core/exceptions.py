from fastapi import HTTPException, status
from typing import Optional, Dict, Any

class BaseAPIException(HTTPException):
    """Base exception for API errors"""
    def __init__(
        self,
        status_code: int,
        detail: str,
        error_code: str,
        headers: Optional[Dict[str, str]] = None
    ):
        super().__init__(status_code=status_code, detail=detail, headers=headers)
        self.error_code = error_code

class AuthenticationError(BaseAPIException):
    """Authentication related errors"""
    def __init__(self, detail: str = "Authentication failed", error_code: str = "AUTH_001"):
        super().__init__(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=detail,
            error_code=error_code,
            headers={"WWW-Authenticate": "Bearer"}
        )

class TokenExpiredError(BaseAPIException):
    """Token expired error"""
    def __init__(self):
        super().__init__(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Token has expired",
            error_code="AUTH_002",
            headers={"WWW-Authenticate": "Bearer"}
        )

class PermissionDeniedError(BaseAPIException):
    """Permission denied error"""
    def __init__(self, detail: str = "Not enough permissions"):
        super().__init__(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=detail,
            error_code="AUTH_003"
        )

class NotFoundError(BaseAPIException):
    """Resource not found error"""
    def __init__(self, detail: str = "Resource not found", error_code: str = "RES_001"):
        super().__init__(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=detail,
            error_code=error_code
        )

class ValidationError(BaseAPIException):
    """Validation error"""
    def __init__(self, detail: str = "Validation failed", error_code: str = "VAL_001"):
        super().__init__(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=detail,
            error_code=error_code
        )

class RateLimitError(BaseAPIException):
    """Rate limit exceeded error"""
    def __init__(self, detail: str = "Rate limit exceeded"):
        super().__init__(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail=detail,
            error_code="RATE_001"
        )

class SubscriptionRequiredError(BaseAPIException):
    """Subscription required error"""
    def __init__(self, detail: str = "Subscription required", error_code: str = "SUB_003"):
        super().__init__(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=detail,
            error_code=error_code
        )