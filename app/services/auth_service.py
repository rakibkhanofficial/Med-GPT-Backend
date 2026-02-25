from sqlalchemy.orm import Session
from datetime import datetime, timedelta
import uuid
import secrets
import string
from typing import Optional, Dict, Any, List  # Make sure List is imported

from app.core.security import (
    get_password_hash, verify_password, create_access_token,
    create_refresh_token, decode_token, generate_secure_token
)
from app.models.user import User, UserRole, UserPlan
from app.models.session import Session as ChatSession
from app.models.subscription import Subscription
from app.schemas.auth import UserRegister, UserLogin, GuestLogin, SocialLogin
from app.core.exceptions import AuthenticationError, NotFoundError
from app.core.config import settings

# Simple logging
import logging
logger = logging.getLogger(__name__)

class AuthService:
    def __init__(self, db: Session, redis_client=None):
        self.db = db
        self.redis = redis_client
    
    async def register(self, request: UserRegister) -> Dict[str, Any]:
        """Register a new user"""
        # Check if user exists
        existing_user = self.db.query(User).filter(
            User.email == request.email
        ).first()
        
        if existing_user:
            raise AuthenticationError("Email already registered")
        
        # Create user
        user_id = str(uuid.uuid4())
        user = User(
            id=user_id,
            user_id=f"user_{user_id[:8]}",
            name=request.name,
            email=request.email,
            phone=request.phone,
            password_hash=get_password_hash(request.password),
            role=UserRole.USER,
            plan=UserPlan.FREE,
            is_verified=False,
            created_at=datetime.utcnow()
        )
        
        self.db.add(user)
        self.db.commit()
        self.db.refresh(user)
        
        # Generate verification token (simplified)
        verification_token = generate_secure_token()
        
        # Generate tokens
        access_token = create_access_token({"sub": str(user.id)})
        refresh_token = create_refresh_token({"sub": str(user.id)})
        
        access_expires = datetime.utcnow() + timedelta(minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES)
        refresh_expires = datetime.utcnow() + timedelta(days=settings.REFRESH_TOKEN_EXPIRE_DAYS)
        
        logger.info(f"User registered: {user.email}")
        
        return {
            "user": {
                "id": str(user.id),
                "user_id": user.user_id,
                "name": user.name,
                "email": user.email,
                "image": user.image,
                "phone": user.phone,
                "role": user.role.value if hasattr(user.role, 'value') else str(user.role),
                "is_verified": user.is_verified
            },
            "access_token": access_token,
            "refresh_token": refresh_token,
            "access_expires_in": access_expires.isoformat(),
            "refresh_expires_in": refresh_expires.isoformat(),
            "expires": refresh_expires.isoformat()
        }
    
    async def login(self, request: UserLogin) -> Dict[str, Any]:
        """Login user"""
        # Find user
        user = self.db.query(User).filter(User.email == request.email).first()
        
        if not user or not verify_password(request.password, user.password_hash):
            raise AuthenticationError("Invalid email or password")
        
        if not user.is_active:
            raise AuthenticationError("Account is deactivated")
        
        # Update last active
        user.last_active = datetime.utcnow()
        self.db.commit()
        
        # Generate tokens
        access_token = create_access_token({"sub": str(user.id)})
        refresh_token = create_refresh_token({"sub": str(user.id)})
        
        access_expires = datetime.utcnow() + timedelta(minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES)
        refresh_expires = datetime.utcnow() + timedelta(days=settings.REFRESH_TOKEN_EXPIRE_DAYS)
        
        # Get subscription info
        subscription = self.db.query(Subscription).filter(
            Subscription.user_id == user.id,
            Subscription.status == "active"
        ).first()
        
        subscription_data = None
        if subscription:
            subscription_data = {
                "plan": subscription.plan,
                "status": subscription.status,
                "start_date": subscription.start_date.isoformat(),
                "expiry_date": subscription.expiry_date.isoformat(),
                "features": await self._get_plan_features(subscription.plan)
            }
        
        logger.info(f"User logged in: {user.email}")
        
        return {
            "user": {
                "id": str(user.id),
                "user_id": user.user_id,
                "name": user.name,
                "email": user.email,
                "image": user.image,
                "phone": user.phone,
                "role": user.role.value if hasattr(user.role, 'value') else str(user.role),
                "is_verified": user.is_verified,
                "subscription": subscription_data
            },
            "access_token": access_token,
            "refresh_token": refresh_token,
            "access_expires_in": access_expires.isoformat(),
            "refresh_expires_in": refresh_expires.isoformat(),
            "expires": refresh_expires.isoformat()
        }
    
    async def guest_login(self, request: GuestLogin) -> Dict[str, Any]:
        """Create or continue guest session"""
        session_id = request.session_id
        
        if not session_id:
            # Create new guest session
            session_id = f"sess_{uuid.uuid4().hex[:12]}"
            
            # Create session in database
            session = ChatSession(
                id=uuid.uuid4(),
                session_id=session_id,
                name="Guest Session",
                is_guest=True,
                status="active",
                created_at=datetime.utcnow(),
                last_active=datetime.utcnow(),
                expires_at=datetime.utcnow() + timedelta(days=1)
            )
            self.db.add(session)
            self.db.commit()
        
        # Generate guest token (shorter expiry)
        access_token = create_access_token(
            {"sub": "guest", "session_id": session_id},
            expires_delta=timedelta(hours=24)
        )
        
        access_expires = datetime.utcnow() + timedelta(hours=24)
        
        return {
            "session_id": session_id,
            "created_at": datetime.utcnow().isoformat(),
            "expires_at": (datetime.utcnow() + timedelta(days=1)).isoformat(),
            "message_count": 0,
            "is_guest": True,
            "access_token": access_token,
            "access_expires_in": access_expires.isoformat(),
            "expires": (datetime.utcnow() + timedelta(days=1)).isoformat()
        }
    
    async def refresh_token(self, refresh_token: str) -> Dict[str, Any]:
        """Refresh access token using refresh token"""
        try:
            payload = decode_token(refresh_token, is_refresh=True)
            user_id = payload.get("sub")
            
            if not user_id or user_id == "guest":
                raise AuthenticationError("Invalid refresh token")
            
            # Generate new tokens
            access_token = create_access_token({"sub": user_id})
            new_refresh_token = create_refresh_token({"sub": user_id})
            
            access_expires = datetime.utcnow() + timedelta(minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES)
            refresh_expires = datetime.utcnow() + timedelta(days=settings.REFRESH_TOKEN_EXPIRE_DAYS)
            
            return {
                "access_token": access_token,
                "refresh_token": new_refresh_token,
                "access_expires_in": access_expires.isoformat(),
                "refresh_expires_in": refresh_expires.isoformat(),
                "expires": refresh_expires.isoformat()
            }
            
        except Exception as e:
            raise AuthenticationError("Invalid refresh token")
    
    async def logout(self, refresh_token: Optional[str] = None):
        """Logout user - blacklist tokens if using Redis"""
        if refresh_token and self.redis:
            # Blacklist refresh token
            await self.redis.setex(
                f"blacklist:{refresh_token}",
                86400 * 30,  # 30 days
                "blacklisted"
            )
    
    async def social_login(self, request: SocialLogin) -> Dict[str, Any]:
        """Handle social login (Google/Apple)"""
        provider = request.provider
        token = request.token
        user_data = request.user_data or {}
        
        if provider == "google":
            return await self._google_login(token, user_data)
        elif provider == "apple":
            return await self._apple_login(token, user_data)
        else:
            raise AuthenticationError(f"Unsupported provider: {provider}")
    
    async def _google_login(self, token: str, user_data: dict) -> Dict[str, Any]:
        """Handle Google login"""
        # This is simplified - implement actual Google OAuth verification
        email = user_data.get("email")
        name = user_data.get("name")
        image = user_data.get("image")
        google_id = user_data.get("id")
        
        if not email:
            raise AuthenticationError("Email not provided by Google")
        
        # Find or create user
        user = self.db.query(User).filter(
            (User.email == email) | (User.google_id == google_id)
        ).first()
        
        if not user:
            # Create new user
            user_id = str(uuid.uuid4())
            user = User(
                id=user_id,
                user_id=f"user_{user_id[:8]}",
                name=name or email.split('@')[0],
                email=email,
                image=image,
                google_id=google_id,
                role=UserRole.USER,
                plan=UserPlan.FREE,
                is_verified=True,
                email_verified_at=datetime.utcnow(),
                created_at=datetime.utcnow()
            )
            self.db.add(user)
            self.db.commit()
            self.db.refresh(user)
        else:
            # Update existing user
            if not user.google_id:
                user.google_id = google_id
            if image and not user.image:
                user.image = image
            user.last_active = datetime.utcnow()
            self.db.commit()
        
        # Generate tokens
        access_token = create_access_token({"sub": str(user.id)})
        refresh_token = create_refresh_token({"sub": str(user.id)})
        
        access_expires = datetime.utcnow() + timedelta(minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES)
        refresh_expires = datetime.utcnow() + timedelta(days=settings.REFRESH_TOKEN_EXPIRE_DAYS)
        
        return {
            "user": {
                "id": str(user.id),
                "user_id": user.user_id,
                "name": user.name,
                "email": user.email,
                "image": user.image,
                "phone": user.phone,
                "role": user.role.value if hasattr(user.role, 'value') else str(user.role),
                "is_verified": user.is_verified,
                "provider": "google"
            },
            "access_token": access_token,
            "refresh_token": refresh_token,
            "access_expires_in": access_expires.isoformat(),
            "refresh_expires_in": refresh_expires.isoformat(),
            "expires": refresh_expires.isoformat()
        }
    
    async def _apple_login(self, token: str, user_data: dict) -> Dict[str, Any]:
        """Handle Apple login - simplified"""
        # Implement Apple login logic
        email = user_data.get("email")
        name = user_data.get("name")
        
        if not email:
            raise AuthenticationError("Email not provided by Apple")
        
        # Simplified implementation
        user_id = str(uuid.uuid4())
        user = User(
            id=user_id,
            user_id=f"user_{user_id[:8]}",
            name=name or email.split('@')[0],
            email=email,
            role=UserRole.USER,
            plan=UserPlan.FREE,
            is_verified=True,
            created_at=datetime.utcnow()
        )
        self.db.add(user)
        self.db.commit()
        
        access_token = create_access_token({"sub": str(user.id)})
        refresh_token = create_refresh_token({"sub": str(user.id)})
        
        return {
            "user": {
                "id": str(user.id),
                "user_id": user.user_id,
                "name": user.name,
                "email": user.email,
                "role": user.role.value if hasattr(user.role, 'value') else str(user.role),
                "is_verified": user.is_verified,
                "provider": "apple"
            },
            "access_token": access_token,
            "refresh_token": refresh_token,
            "access_expires_in": (datetime.utcnow() + timedelta(minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES)).isoformat(),
            "refresh_expires_in": (datetime.utcnow() + timedelta(days=settings.REFRESH_TOKEN_EXPIRE_DAYS)).isoformat(),
            "expires": (datetime.utcnow() + timedelta(days=settings.REFRESH_TOKEN_EXPIRE_DAYS)).isoformat()
        }
    
    async def forgot_password(self, email: str):
        """Send password reset email"""
        user = self.db.query(User).filter(User.email == email).first()
        
        if not user:
            # Don't reveal that user doesn't exist
            return
        
        # Generate reset token
        reset_token = generate_secure_token()
        if self.redis:
            await self.redis.setex(
                f"reset:{reset_token}",
                3600,  # 1 hour
                user.id
            )
        
        logger.info(f"Password reset requested for: {email}")
    
    async def reset_password(self, token: str, new_password: str):
        """Reset password using token"""
        if not self.redis:
            raise AuthenticationError("Password reset not available")
            
        user_id = await self.redis.get(f"reset:{token}")
        
        if not user_id:
            raise AuthenticationError("Invalid or expired reset token")
        
        user = self.db.query(User).filter(User.id == user_id).first()
        
        if not user:
            raise AuthenticationError("User not found")
        
        # Update password
        user.password_hash = get_password_hash(new_password)
        self.db.commit()
        
        # Delete used token
        await self.redis.delete(f"reset:{token}")
        
        logger.info(f"Password reset for user: {user.email}")
    
    async def verify_email(self, token: str):
        """Verify email address"""
        if not self.redis:
            # If no redis, just mark as verified (simplified)
            # In production, you'd want to implement proper verification
            logger.info("Email verification skipped (no redis)")
            return
            
        user_id = await self.redis.get(f"verify:{token}")
        
        if not user_id:
            raise AuthenticationError("Invalid or expired verification token")
        
        user = self.db.query(User).filter(User.id == user_id).first()
        
        if not user:
            raise AuthenticationError("User not found")
        
        user.is_verified = True
        user.email_verified_at = datetime.utcnow()
        self.db.commit()
        
        # Delete used token
        await self.redis.delete(f"verify:{token}")
        
        logger.info(f"Email verified for user: {user.email}")
    
    async def _get_plan_features(self, plan: str) -> List[str]:
        """Get features for a plan"""
        features = {
            "free": [
                "10 messages per day",
                "Basic chat support",
                "File upload (max 5MB)",
                "7-day history retention"
            ],
            "pro": [
                "Unlimited messages",
                "Medical image analysis",
                "PDF report analysis",
                "File upload (max 50MB)",
                "30-day history retention",
                "Web search integration"
            ],
            "enterprise": [
                "Everything in Pro",
                "Priority support",
                "Custom AI training",
                "API access",
                "Team collaboration",
                "Unlimited history",
                "File upload (max 200MB)"
            ]
        }
        return features.get(plan, [])