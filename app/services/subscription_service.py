"""
Subscription management service
"""
from sqlalchemy.orm import Session
from datetime import datetime, timedelta
from typing import Optional, List, Dict, Any
import uuid

from app.models.user import User
from app.models.subscription import Subscription, Invoice
from app.schemas.subscription import SubscribeRequest
from app.core.exceptions import NotFoundError, ValidationError, PermissionDeniedError
from app.core.config import settings

import logging
logger = logging.getLogger(__name__)

class SubscriptionService:
    def __init__(self, db: Session):
        self.db = db
    
    async def get_plans(self) -> List[Dict[str, Any]]:
        """Get all available subscription plans"""
        # Define available plans
        plans = [
            {
                "id": "free",
                "name": "Free",
                "price": 0,
                "currency": "BDT",
                "interval": "month",
                "features": [
                    "10 messages per day",
                    "Basic chat support",
                    "File upload (max 5MB)",
                    "7-day history retention",
                    "5 active sessions"
                ],
                "limits": {
                    "messagesPerDay": 10,
                    "fileSize": 5,
                    "historyDays": 7,
                    "sessions": 5
                }
            },
            {
                "id": "pro",
                "name": "Pro",
                "price": 499,
                "currency": "BDT",
                "interval": "month",
                "popular": True,
                "features": [
                    "Unlimited messages",
                    "Medical image analysis",
                    "PDF report analysis",
                    "File upload (max 50MB)",
                    "30-day history retention",
                    "Web search integration",
                    "Priority support"
                ],
                "limits": {
                    "fileSize": 50,
                    "historyDays": 30,
                    "sessions": "unlimited"
                }
            },
            {
                "id": "enterprise",
                "name": "Enterprise",
                "price": 1999,
                "currency": "BDT",
                "interval": "month",
                "features": [
                    "Everything in Pro",
                    "Custom AI training",
                    "API access",
                    "Team collaboration",
                    "Dedicated account manager",
                    "SLA guarantee",
                    "Unlimited history",
                    "File upload (max 200MB)",
                    "SSO integration"
                ],
                "limits": {
                    "fileSize": 200,
                    "historyDays": "unlimited",
                    "sessions": "unlimited",
                    "teamMembers": 10
                }
            }
        ]
        return plans
    
    async def get_current_subscription(self, user_id: str) -> Optional[Dict[str, Any]]:
        """Get current subscription for a user"""
        subscription = self.db.query(Subscription).filter(
            Subscription.user_id == user_id,
            Subscription.status.in_(["active", "cancelled"])
        ).first()
        
        if not subscription:
            return None
        
        # Get plan details
        plans = await self.get_plans()
        plan_details = next((p for p in plans if p["id"] == subscription.plan), {})
        
        # Calculate usage (simplified)
        from app.models.message import Message
        from app.models.session import Session
        from app.models.file import File
        
        messages_used = self.db.query(Message).join(
            Session, Message.session_id == Session.id
        ).filter(
            Session.user_id == user_id
        ).count()
        
        files_used = self.db.query(File).filter(
            File.user_id == user_id
        ).count()
        
        storage_used = self.db.query(File).filter(
            File.user_id == user_id
        ).with_entities(File.file_size).all()
        total_storage = sum([f[0] for f in storage_used]) // (1024 * 1024)  # Convert to MB
        
        return {
            "id": str(subscription.id),
            "plan": subscription.plan,
            "status": subscription.status,
            "start_date": subscription.start_date.isoformat(),
            "expiry_date": subscription.expiry_date.isoformat(),
            "auto_renew": subscription.auto_renew,
            "cancel_at_period_end": subscription.cancel_at_period_end,
            "features": plan_details.get("features", []),
            "usage": {
                "messages_used": messages_used,
                "messages_limit": plan_details.get("limits", {}).get("messagesPerDay", "unlimited"),
                "files_used": files_used,
                "files_limit": plan_details.get("limits", {}).get("fileSize", "unlimited"),
                "storage_used": total_storage,
                "storage_limit": plan_details.get("limits", {}).get("storage", "unlimited")
            },
            "next_billing_date": subscription.expiry_date.isoformat() if subscription.auto_renew else None,
            "next_billing_amount": plan_details.get("price", 0)
        }
    
    async def subscribe(self, user_id: str, request: SubscribeRequest) -> Dict[str, Any]:
        """Subscribe to a plan"""
        # Check if user already has active subscription
        existing = self.db.query(Subscription).filter(
            Subscription.user_id == user_id,
            Subscription.status == "active"
        ).first()
        
        if existing:
            raise ValidationError("User already has an active subscription")
        
        # Get plan details
        plans = await self.get_plans()
        plan = next((p for p in plans if p["id"] == request.plan_id), None)
        
        if not plan:
            raise ValidationError("Invalid plan")
        
        # Calculate dates
        start_date = datetime.utcnow()
        if request.interval == "month":
            expiry_date = start_date + timedelta(days=30)
        elif request.interval == "year":
            expiry_date = start_date + timedelta(days=365)
        else:
            expiry_date = start_date + timedelta(days=30)
        
        # Create subscription
        subscription_id = str(uuid.uuid4())
        subscription = Subscription(
            id=uuid.uuid4(),
            subscription_id=f"sub_{subscription_id[:8]}",
            user_id=user_id,
            plan=request.plan_id,
            status="active",
            price=plan["price"],
            currency=plan["currency"],
            interval=request.interval,
            start_date=start_date,
            expiry_date=expiry_date,
            auto_renew=True,
            payment_method=request.payment_details
        )
        
        self.db.add(subscription)
        
        # Create invoice
        invoice_id = str(uuid.uuid4())
        invoice = Invoice(
            id=uuid.uuid4(),
            invoice_id=f"inv_{invoice_id[:8]}",
            subscription_id=subscription.id,
            user_id=user_id,
            amount=plan["price"],
            currency=plan["currency"],
            status="paid",
            payment_method=request.payment_method,
            transaction_id=request.payment_details.get("transaction_id"),
            paid_at=datetime.utcnow(),
            created_at=datetime.utcnow()
        )
        
        self.db.add(invoice)
        
        # Update user plan
        user = self.db.query(User).filter(User.id == user_id).first()
        if user:
            user.plan = request.plan_id
        
        self.db.commit()
        self.db.refresh(subscription)
        
        logger.info(f"User {user_id} subscribed to {request.plan_id} plan")
        
        return {
            "id": subscription.subscription_id,
            "plan": subscription.plan,
            "status": subscription.status,
            "start_date": subscription.start_date.isoformat(),
            "expiry_date": subscription.expiry_date.isoformat(),
            "auto_renew": subscription.auto_renew,
            "features": plan["features"]
        }
    
    async def cancel_subscription(self, user_id: str) -> Dict[str, Any]:
        """Cancel current subscription"""
        subscription = self.db.query(Subscription).filter(
            Subscription.user_id == user_id,
            Subscription.status == "active"
        ).first()
        
        if not subscription:
            raise NotFoundError("No active subscription found")
        
        subscription.cancel_at_period_end = True
        subscription.status = "cancelled"
        subscription.cancelled_at = datetime.utcnow()
        
        self.db.commit()
        
        logger.info(f"Subscription cancelled for user {user_id}")
        
        return {
            "id": subscription.subscription_id,
            "status": subscription.status,
            "expiry_date": subscription.expiry_date.isoformat(),
            "message": "Subscription will end at the current billing period"
        }
    
    async def reactivate_subscription(self, user_id: str) -> Dict[str, Any]:
        """Reactivate a cancelled subscription"""
        subscription = self.db.query(Subscription).filter(
            Subscription.user_id == user_id,
            Subscription.status == "cancelled",
            Subscription.expiry_date > datetime.utcnow()
        ).first()
        
        if not subscription:
            raise NotFoundError("No eligible cancelled subscription found")
        
        subscription.status = "active"
        subscription.cancel_at_period_end = False
        subscription.cancelled_at = None
        
        self.db.commit()
        
        logger.info(f"Subscription reactivated for user {user_id}")
        
        return {
            "id": subscription.subscription_id,
            "status": subscription.status,
            "expiry_date": subscription.expiry_date.isoformat()
        }
    
    async def upgrade_plan(self, user_id: str, new_plan_id: str) -> Dict[str, Any]:
        """Upgrade to a higher plan"""
        subscription = self.db.query(Subscription).filter(
            Subscription.user_id == user_id,
            Subscription.status == "active"
        ).first()
        
        if not subscription:
            raise NotFoundError("No active subscription found")
        
        if subscription.plan == new_plan_id:
            raise ValidationError("Already subscribed to this plan")
        
        # Get plan details
        plans = await self.get_plans()
        old_plan = next((p for p in plans if p["id"] == subscription.plan), {})
        new_plan = next((p for p in plans if p["id"] == new_plan_id), {})
        
        if new_plan["price"] <= old_plan["price"]:
            raise ValidationError("New plan must have higher price for upgrade")
        
        # Update subscription
        subscription.plan = new_plan_id
        subscription.price = new_plan["price"]
        
        # Update user plan
        user = self.db.query(User).filter(User.id == user_id).first()
        if user:
            user.plan = new_plan_id
        
        self.db.commit()
        
        logger.info(f"User {user_id} upgraded from {old_plan['id']} to {new_plan_id}")
        
        return {
            "id": subscription.subscription_id,
            "plan": subscription.plan,
            "status": subscription.status,
            "expiry_date": subscription.expiry_date.isoformat()
        }
    
    async def get_invoices(self, user_id: str, page: int = 1, limit: int = 20) -> Dict[str, Any]:
        """Get user's invoices"""
        query = self.db.query(Invoice).filter(Invoice.user_id == user_id)
        
        total = query.count()
        invoices = query.order_by(Invoice.created_at.desc()).offset((page - 1) * limit).limit(limit).all()
        
        return {
            "data": [
                {
                    "id": inv.invoice_id,
                    "amount": inv.amount,
                    "currency": inv.currency,
                    "status": inv.status,
                    "payment_method": inv.payment_method,
                    "paid_at": inv.paid_at.isoformat() if inv.paid_at else None,
                    "created_at": inv.created_at.isoformat(),
                    "items": [
                        {
                            "description": f"{inv.subscription.plan} Plan Subscription",
                            "quantity": 1,
                            "unit_price": inv.amount,
                            "amount": inv.amount
                        }
                    ] if inv.subscription else [],
                    "subtotal": inv.amount,
                    "tax": 0,
                    "total": inv.amount
                }
                for inv in invoices
            ],
            "pagination": {
                "page": page,
                "limit": limit,
                "total": total,
                "pages": (total + limit - 1) // limit
            }
        }
    
    async def get_daily_stats(self, date: datetime) -> Dict[str, Any]:
        """Get daily subscription stats for admin"""
        start_of_day = datetime(date.year, date.month, date.day)
        end_of_day = start_of_day + timedelta(days=1)
        
        new_subscriptions = self.db.query(Subscription).filter(
            Subscription.created_at >= start_of_day,
            Subscription.created_at < end_of_day
        ).count()
        
        revenue = self.db.query(Invoice).filter(
            Invoice.created_at >= start_of_day,
            Invoice.created_at < end_of_day,
            Invoice.status == "paid"
        ).with_entities(Invoice.amount).all()
        
        total_revenue = sum([r[0] for r in revenue])
        
        return {
            "date": date.date().isoformat(),
            "new_subscriptions": new_subscriptions,
            "revenue": total_revenue,
            "active_subscriptions": self.db.query(Subscription).filter(Subscription.status == "active").count()
        }