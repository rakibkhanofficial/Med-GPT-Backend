from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session
from typing import List, Optional

from app.core.database import get_db
from app.core.security import get_current_active_user, get_current_admin_user
from app.models.user import User
from app.schemas.subscription import (
    Plan, SubscribeRequest, SubscriptionResponse, InvoiceResponse
)
from app.services.subscription_service import SubscriptionService
from app.core.exceptions import SubscriptionRequiredError

router = APIRouter(prefix="/subscription", tags=["Subscription"])

@router.get("/plans", response_model=List[Plan])
async def get_subscription_plans(
    db: Session = Depends(get_db)
):
    """Get all available subscription plans"""
    service = SubscriptionService(db)
    plans = await service.get_plans()
    return plans

@router.get("/current", response_model=SubscriptionResponse)
async def get_current_subscription(
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db)
):
    """Get current user's subscription"""
    service = SubscriptionService(db)
    subscription = await service.get_current_subscription(current_user.id)
    if not subscription:
        raise SubscriptionRequiredError("No active subscription found")
    return subscription

@router.post("/subscribe", response_model=SubscriptionResponse)
async def subscribe_to_plan(
    request: SubscribeRequest,
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db)
):
    """Subscribe to a plan"""
    service = SubscriptionService(db)
    subscription = await service.subscribe(current_user.id, request)
    return subscription

@router.post("/cancel")
async def cancel_subscription(
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db)
):
    """Cancel current subscription"""
    service = SubscriptionService(db)
    result = await service.cancel_subscription(current_user.id)
    return {"success": True, "data": result}

@router.post("/reactivate")
async def reactivate_subscription(
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db)
):
    """Reactivate cancelled subscription"""
    service = SubscriptionService(db)
    result = await service.reactivate_subscription(current_user.id)
    return {"success": True, "data": result}

@router.post("/upgrade")
async def upgrade_plan(
    plan_id: str,
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db)
):
    """Upgrade to a higher plan"""
    service = SubscriptionService(db)
    result = await service.upgrade_plan(current_user.id, plan_id)
    return {"success": True, "data": result}

@router.get("/invoices", response_model=List[InvoiceResponse])
async def get_invoices(
    page: int = Query(1, ge=1),
    limit: int = Query(20, ge=1, le=100),
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db)
):
    """Get user's billing history"""
    service = SubscriptionService(db)
    invoices = await service.get_invoices(current_user.id, page, limit)
    return invoices