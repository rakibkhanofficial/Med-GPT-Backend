"""
Rate limiting utilities
"""
import time
from typing import Optional, Tuple, Dict
from fastapi import Request, HTTPException, status
from redis import Redis

from app.core.config import settings
from app.models.user import User

class RateLimiter:
    """Redis-based rate limiter"""
    
    def __init__(self, redis_client: Redis):
        self.redis = redis_client
    
    async def check_rate_limit(
        self,
        key: str,
        limit: int,
        window: int = 60
    ) -> Tuple[bool, Dict[str, int]]:
        """
        Check if request is within rate limit
        
        Returns:
            Tuple[bool, Dict]: (is_allowed, headers)
        """
        now = time.time()
        window_start = now - window
        
        # Clean old requests
        await self.redis.zremrangebyscore(key, 0, window_start)
        
        # Count requests in current window
        request_count = await self.redis.zcard(key)
        
        if request_count >= limit:
            # Get oldest request time for retry-after
            oldest = await self.redis.zrange(key, 0, 0, withscores=True)
            retry_after = int(window - (now - oldest[0][1])) if oldest else window
            
            headers = {
                "X-RateLimit-Limit": limit,
                "X-RateLimit-Remaining": 0,
                "X-RateLimit-Reset": int(now + retry_after)
            }
            return False, headers
        
        # Add current request
        await self.redis.zadd(key, {str(now): now})
        await self.redis.expire(key, window)
        
        headers = {
            "X-RateLimit-Limit": limit,
            "X-RateLimit-Remaining": limit - (request_count + 1),
            "X-RateLimit-Reset": int(now + window)
        }
        return True, headers
    
    async def get_remaining(self, key: str, limit: int, window: int = 60) -> int:
        """Get remaining requests for key"""
        now = time.time()
        window_start = now - window
        
        await self.redis.zremrangebyscore(key, 0, window_start)
        request_count = await self.redis.zcard(key)
        
        return max(0, limit - request_count)

async def check_rate_limit(
    client_id: str,
    user: Optional[User],
    redis_client: Redis
) -> None:
    """
    Check rate limit for client
    
    Args:
        client_id: Client identifier (IP or user ID)
        user: User object if authenticated
        redis_client: Redis client
    
    Raises:
        HTTPException: If rate limit exceeded
    """
    if not settings.RATE_LIMIT_ENABLED:
        return
    
    # Determine rate limit based on user plan
    if user:
        if user.plan == "enterprise":
            limit = settings.RATE_LIMIT_ENTERPRISE
        elif user.plan == "pro":
            limit = settings.RATE_LIMIT_PRO
        else:
            limit = settings.RATE_LIMIT_FREE
    else:
        limit = settings.RATE_LIMIT_GUEST
        client_id = f"guest:{client_id}"
    
    rate_limiter = RateLimiter(redis_client)
    key = f"rate_limit:{client_id}"
    
    allowed, headers = await rate_limiter.check_rate_limit(key, limit)
    
    if not allowed:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="Rate limit exceeded. Please try again later.",
            headers=headers
        )