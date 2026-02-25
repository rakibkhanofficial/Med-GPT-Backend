from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session
from typing import Optional, List
from datetime import datetime, timedelta

from app.core.database import get_db, get_redis
from app.core.security import get_current_admin_user
from app.models.user import User
from app.schemas.user import UserProfileResponse
from app.services.admin_service import AdminService
from app.schemas.subscription import SubscriptionResponse

router = APIRouter(prefix="/admin", tags=["Admin"])

@router.get("/dashboard")
async def admin_dashboard(
    from_date: Optional[str] = None,
    to_date: Optional[str] = None,
    admin: User = Depends(get_current_admin_user),
    db: Session = Depends(get_db),
    redis_client = Depends(get_redis)
):
    """Get admin dashboard overview"""
    service = AdminService(db, redis_client)
    dashboard = await service.get_dashboard_overview(from_date, to_date)
    return {"success": True, "data": dashboard}

@router.get("/analytics/users")
async def user_analytics(
    from_date: Optional[str] = None,
    to_date: Optional[str] = None,
    interval: str = "day",
    admin: User = Depends(get_current_admin_user),
    db: Session = Depends(get_db)
):
    """Get user analytics"""
    service = AdminService(db)
    analytics = await service.get_user_analytics(from_date, to_date, interval)
    return {"success": True, "data": analytics}

@router.get("/analytics/chats")
async def chat_analytics(
    from_date: Optional[str] = None,
    to_date: Optional[str] = None,
    admin: User = Depends(get_current_admin_user),
    db: Session = Depends(get_db)
):
    """Get chat analytics"""
    service = AdminService(db)
    analytics = await service.get_chat_analytics(from_date, to_date)
    return {"success": True, "data": analytics}

@router.get("/analytics/revenue")
async def revenue_analytics(
    from_date: Optional[str] = None,
    to_date: Optional[str] = None,
    interval: str = "month",
    admin: User = Depends(get_current_admin_user),
    db: Session = Depends(get_db)
):
    """Get revenue analytics"""
    service = AdminService(db)
    analytics = await service.get_revenue_analytics(from_date, to_date, interval)
    return {"success": True, "data": analytics}

@router.get("/users", response_model=List[UserProfileResponse])
async def list_all_users(
    page: int = Query(1, ge=1),
    limit: int = Query(20, ge=1, le=100),
    role: Optional[str] = None,
    plan: Optional[str] = None,
    status: Optional[str] = None,
    search: Optional[str] = None,
    admin: User = Depends(get_current_admin_user),
    db: Session = Depends(get_db)
):
    """List all users with filters"""
    service = AdminService(db)
    users = await service.list_users(page, limit, role, plan, status, search)
    return users

@router.get("/users/{user_id}")
async def get_user_details(
    user_id: str,
    admin: User = Depends(get_current_admin_user),
    db: Session = Depends(get_db)
):
    """Get detailed user information"""
    service = AdminService(db)
    user = await service.get_user_details(user_id)
    return {"success": True, "data": user}

@router.put("/users/{user_id}/status")
async def update_user_status(
    user_id: str,
    status: str,
    reason: Optional[str] = None,
    admin: User = Depends(get_current_admin_user),
    db: Session = Depends(get_db)
):
    """Update user status (active/suspended/banned)"""
    service = AdminService(db)
    result = await service.update_user_status(user_id, status, reason)
    return {"success": True, "data": result}

@router.get("/subscriptions")
async def manage_subscriptions(
    status: Optional[str] = None,
    plan: Optional[str] = None,
    page: int = Query(1, ge=1),
    limit: int = Query(20, ge=1, le=100),
    admin: User = Depends(get_current_admin_user),
    db: Session = Depends(get_db)
):
    """Manage all subscriptions"""
    service = AdminService(db)
    subscriptions = await service.list_subscriptions(status, plan, page, limit)
    return {"success": True, "data": subscriptions}

@router.post("/broadcast")
async def send_broadcast(
    title: str,
    message: str,
    target_type: str,
    target_plans: Optional[List[str]] = None,
    scheduled_for: Optional[str] = None,
    admin: User = Depends(get_current_admin_user),
    db: Session = Depends(get_db)
):
    """Send broadcast message to users"""
    service = AdminService(db)
    result = await service.send_broadcast(
        title, message, target_type, target_plans, scheduled_for
    )
    return {"success": True, "data": result}

@router.get("/feedback")
async def get_user_feedback(
    page: int = Query(1, ge=1),
    limit: int = Query(20, ge=1, le=100),
    processed: Optional[bool] = None,
    admin: User = Depends(get_current_admin_user),
    db: Session = Depends(get_db)
):
    """Get user feedback"""
    service = AdminService(db)
    feedback = await service.get_feedback(page, limit, processed)
    return {"success": True, "data": feedback}