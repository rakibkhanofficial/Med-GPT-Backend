"""
Admin service for dashboard and analytics
"""
from sqlalchemy.orm import Session
from sqlalchemy import func, desc
from datetime import datetime, timedelta, date
from typing import Optional, List, Dict, Any, Tuple
import uuid

from app.models.user import User, UserRole, UserPlan
from app.models.session import Session as ChatSession
from app.models.message import Message
from app.models.subscription import Subscription, Invoice
from app.models.feedback import Feedback
from app.core.exceptions import NotFoundError, ValidationError, PermissionDeniedError
from app.core.config import settings

import logging
logger = logging.getLogger(__name__)

class AdminService:
    def __init__(self, db: Session, redis_client=None):
        self.db = db
        self.redis = redis_client
    
    async def get_dashboard_overview(
        self, 
        from_date: Optional[str] = None, 
        to_date: Optional[str] = None
    ) -> Dict[str, Any]:
        """Get admin dashboard overview"""
        # Parse dates
        if from_date:
            start_date = datetime.fromisoformat(from_date.replace('Z', '+00:00'))
        else:
            start_date = datetime.utcnow() - timedelta(days=30)
        
        if to_date:
            end_date = datetime.fromisoformat(to_date.replace('Z', '+00:00'))
        else:
            end_date = datetime.utcnow()
        
        # Get user stats
        total_users = self.db.query(User).count()
        active_today = self.db.query(User).filter(
            User.last_active >= datetime.utcnow() - timedelta(days=1)
        ).count()
        
        active_this_week = self.db.query(User).filter(
            User.last_active >= datetime.utcnow() - timedelta(days=7)
        ).count()
        
        active_this_month = self.db.query(User).filter(
            User.last_active >= datetime.utcnow() - timedelta(days=30)
        ).count()
        
        new_users = self.db.query(User).filter(
            User.created_at >= start_date,
            User.created_at <= end_date
        ).count()
        
        # Get session stats
        total_sessions = self.db.query(ChatSession).count()
        total_messages = self.db.query(Message).count()
        
        # Get file stats
        from app.models.file import File
        total_files = self.db.query(File).count()
        
        # Get revenue stats
        total_revenue = self.db.query(func.sum(Invoice.amount)).filter(
            Invoice.status == 'paid'
        ).scalar() or 0
        
        revenue_this_month = self.db.query(func.sum(Invoice.amount)).filter(
            Invoice.status == 'paid',
            Invoice.paid_at >= datetime.utcnow() - timedelta(days=30)
        ).scalar() or 0
        
        # User growth chart data
        user_growth = []
        for i in range(30):
            day = end_date - timedelta(days=i)
            next_day = day + timedelta(days=1)
            
            count = self.db.query(User).filter(
                User.created_at >= day,
                User.created_at < next_day
            ).count()
            
            user_growth.append({
                "date": day.date().isoformat(),
                "users": count
            })
        
        user_growth.reverse()
        
        # Revenue chart data
        revenue_data = []
        for i in range(30):
            day = end_date - timedelta(days=i)
            next_day = day + timedelta(days=1)
            
            amount = self.db.query(func.sum(Invoice.amount)).filter(
                Invoice.status == 'paid',
                Invoice.paid_at >= day,
                Invoice.paid_at < next_day
            ).scalar() or 0
            
            revenue_data.append({
                "date": day.date().isoformat(),
                "amount": float(amount)
            })
        
        revenue_data.reverse()
        
        # Usage by task type
        usage_by_type = self.db.query(
            Message.task_type,
            func.count(Message.id).label('count')
        ).filter(
            Message.created_at >= start_date,
            Message.created_at <= end_date
        ).group_by(Message.task_type).all()
        
        # Recent activities
        recent_activities = await self._get_recent_activities(limit=10)
        
        # System alerts
        alerts = await self._get_system_alerts()
        
        return {
            "overview": {
                "total_users": total_users,
                "active_today": active_today,
                "active_this_week": active_this_week,
                "active_this_month": active_this_month,
                "total_sessions": total_sessions,
                "total_messages": total_messages,
                "total_files": total_files,
                "total_revenue": float(total_revenue),
                "revenue_this_month": float(revenue_this_month)
            },
            "charts": {
                "user_growth": user_growth,
                "revenue": revenue_data,
                "usage": {
                    task_type or "unknown": count 
                    for task_type, count in usage_by_type
                }
            },
            "recent_activities": recent_activities,
            "alerts": alerts
        }
    
    async def get_user_analytics(
        self,
        from_date: Optional[str] = None,
        to_date: Optional[str] = None,
        interval: str = "day"
    ) -> Dict[str, Any]:
        """Get user analytics"""
        # Parse dates
        if from_date:
            start_date = datetime.fromisoformat(from_date.replace('Z', '+00:00'))
        else:
            start_date = datetime.utcnow() - timedelta(days=30)
        
        if to_date:
            end_date = datetime.fromisoformat(to_date.replace('Z', '+00:00'))
        else:
            end_date = datetime.utcnow()
        
        # Summary stats
        total_users = self.db.query(User).count()
        active_users = self.db.query(User).filter(
            User.last_active >= datetime.utcnow() - timedelta(days=30)
        ).count()
        
        new_users = self.db.query(User).filter(
            User.created_at >= start_date,
            User.created_at <= end_date
        ).count()
        
        # Churned users (not active in last 30 days, created > 30 days ago)
        churned = self.db.query(User).filter(
            User.last_active < datetime.utcnow() - timedelta(days=30),
            User.created_at < datetime.utcnow() - timedelta(days=30)
        ).count()
        
        # Retention rates
        retention = await self._calculate_retention()
        
        # Users by plan
        by_plan = self.db.query(
            User.plan,
            func.count(User.id).label('count')
        ).group_by(User.plan).all()
        
        # Users by status
        by_status = {
            "active": self.db.query(User).filter(User.is_active == True).count(),
            "inactive": self.db.query(User).filter(User.is_active == False).count(),
            "suspended": 0,  # You can add this field if needed
            "banned": 0
        }
        
        # Users by role
        by_role = self.db.query(
            User.role,
            func.count(User.id).label('count')
        ).group_by(User.role).all()
        
        # Users by region (simplified - you'd need location data)
        by_region = {
            "dhaka": 0,
            "chittagong": 0,
            "sylhet": 0,
            "other": total_users
        }
        
        # Timeline data
        timeline = []
        current = start_date
        while current <= end_date:
            next_period = current + timedelta(days=1) if interval == "day" else current + timedelta(days=7)
            
            new = self.db.query(User).filter(
                User.created_at >= current,
                User.created_at < next_period
            ).count()
            
            active = self.db.query(User).filter(
                User.last_active >= current,
                User.last_active < next_period
            ).count()
            
            timeline.append({
                "date": current.date().isoformat(),
                "new": new,
                "active": active
            })
            
            current = next_period
        
        return {
            "summary": {
                "total": total_users,
                "active": active_users,
                "new": new_users,
                "churned": churned,
                "retention": retention
            },
            "by_plan": {plan.value if hasattr(plan, 'value') else plan: count for plan, count in by_plan},
            "by_status": by_status,
            "by_role": {role.value if hasattr(role, 'value') else role: count for role, count in by_role},
            "by_region": by_region,
            "timeline": timeline
        }
    
    async def get_chat_analytics(
        self,
        from_date: Optional[str] = None,
        to_date: Optional[str] = None
    ) -> Dict[str, Any]:
        """Get chat analytics"""
        # Parse dates
        if from_date:
            start_date = datetime.fromisoformat(from_date.replace('Z', '+00:00'))
        else:
            start_date = datetime.utcnow() - timedelta(days=30)
        
        if to_date:
            end_date = datetime.fromisoformat(to_date.replace('Z', '+00:00'))
        else:
            end_date = datetime.utcnow()
        
        # Total chats and messages
        total_chats = self.db.query(ChatSession).filter(
            ChatSession.created_at >= start_date,
            ChatSession.created_at <= end_date
        ).count()
        
        total_messages = self.db.query(Message).filter(
            Message.created_at >= start_date,
            Message.created_at <= end_date
        ).count()
        
        # Average messages per chat
        avg_messages = total_messages / total_chats if total_chats > 0 else 0
        
        # Average response time (simplified)
        avg_response_time = 2.3  # You'd calculate this from actual data
        
        # Average tokens per response
        avg_tokens = self.db.query(func.avg(Message.tokens)).filter(
            Message.role == 'assistant',
            Message.tokens.isnot(None)
        ).scalar() or 156
        
        # Total tokens
        total_tokens = self.db.query(func.sum(Message.tokens)).filter(
            Message.tokens.isnot(None)
        ).scalar() or 0
        
        # By task type
        by_task_type = self.db.query(
            Message.task_type,
            func.count(Message.id).label('count')
        ).filter(
            Message.created_at >= start_date,
            Message.created_at <= end_date
        ).group_by(Message.task_type).all()
        
        # By hour (for heatmap)
        by_hour = {}
        for hour in range(24):
            count = self.db.query(Message).filter(
                func.extract('hour', Message.created_at) == hour,
                Message.created_at >= start_date,
                Message.created_at <= end_date
            ).count()
            by_hour[hour] = count
        
        # Popular topics (simplified - you'd need NLP)
        popular_topics = [
            {"topic": "headache", "count": 120},
            {"topic": "fever", "count": 98},
            {"topic": "cough", "count": 85},
            {"topic": "pain", "count": 76},
            {"topic": "diabetes", "count": 54}
        ]
        
        # File uploads
        from app.models.file import File
        total_files = self.db.query(File).filter(
            File.created_at >= start_date,
            File.created_at <= end_date
        ).count()
        
        images = self.db.query(File).filter(
            File.file_type == 'image',
            File.created_at >= start_date,
            File.created_at <= end_date
        ).count()
        
        pdfs = self.db.query(File).filter(
            File.file_type == 'pdf',
            File.created_at >= start_date,
            File.created_at <= end_date
        ).count()
        
        by_file_type = self.db.query(
            File.file_type,
            func.count(File.id).label('count')
        ).filter(
            File.created_at >= start_date,
            File.created_at <= end_date
        ).group_by(File.file_type).all()
        
        return {
            "summary": {
                "total_chats": total_chats,
                "total_messages": total_messages,
                "avg_messages_per_chat": round(avg_messages, 2),
                "avg_response_time": avg_response_time,
                "avg_tokens_per_response": int(avg_tokens),
                "total_tokens": int(total_tokens)
            },
            "by_task_type": {task_type or "unknown": count for task_type, count in by_task_type},
            "by_hour": by_hour,
            "popular_topics": popular_topics,
            "file_uploads": {
                "total": total_files,
                "images": images,
                "pdfs": pdfs,
                "by_type": {ftype or "other": count for ftype, count in by_file_type}
            }
        }
    
    async def get_revenue_analytics(
        self,
        from_date: Optional[str] = None,
        to_date: Optional[str] = None,
        interval: str = "month"
    ) -> Dict[str, Any]:
        """Get revenue analytics"""
        # Parse dates
        if from_date:
            start_date = datetime.fromisoformat(from_date.replace('Z', '+00:00'))
        else:
            start_date = datetime.utcnow() - timedelta(days=365)
        
        if to_date:
            end_date = datetime.fromisoformat(to_date.replace('Z', '+00:00'))
        else:
            end_date = datetime.utcnow()
        
        # Total revenue
        total_revenue = self.db.query(func.sum(Invoice.amount)).filter(
            Invoice.status == 'paid'
        ).scalar() or 0
        
        # Monthly recurring revenue
        active_subscriptions = self.db.query(Subscription).filter(
            Subscription.status == 'active'
        ).count()
        
        avg_subscription_value = self.db.query(func.avg(Subscription.price)).filter(
            Subscription.status == 'active'
        ).scalar() or 0
        
        mrr = active_subscriptions * (avg_subscription_value or 0)
        
        # Revenue by plan
        by_plan = self.db.query(
            Subscription.plan,
            func.sum(Invoice.amount).label('total')
        ).join(Invoice, Invoice.subscription_id == Subscription.id).filter(
            Invoice.status == 'paid',
            Invoice.paid_at >= start_date,
            Invoice.paid_at <= end_date
        ).group_by(Subscription.plan).all()
        
        # Revenue by payment method
        by_payment = self.db.query(
            Invoice.payment_method,
            func.sum(Invoice.amount).label('total')
        ).filter(
            Invoice.status == 'paid',
            Invoice.paid_at >= start_date,
            Invoice.paid_at <= end_date
        ).group_by(Invoice.payment_method).all()
        
        # Timeline
        timeline = []
        current = start_date
        
        delta = timedelta(days=30) if interval == "month" else timedelta(days=7)
        
        while current <= end_date:
            next_period = current + delta
            
            amount = self.db.query(func.sum(Invoice.amount)).filter(
                Invoice.status == 'paid',
                Invoice.paid_at >= current,
                Invoice.paid_at < next_period
            ).scalar() or 0
            
            timeline.append({
                "date": current.date().isoformat(),
                "amount": float(amount)
            })
            
            current = next_period
        
        return {
            "summary": {
                "total_revenue": float(total_revenue),
                "mrr": float(mrr),
                "active_subscriptions": active_subscriptions,
                "avg_subscription_value": float(avg_subscription_value)
            },
            "by_plan": {plan or "unknown": float(amount) for plan, amount in by_plan},
            "by_payment_method": {method or "unknown": float(amount) for method, amount in by_payment},
            "timeline": timeline
        }
    
    async def list_users(
        self,
        page: int = 1,
        limit: int = 20,
        role: Optional[str] = None,
        plan: Optional[str] = None,
        status: Optional[str] = None,
        search: Optional[str] = None
    ) -> Dict[str, Any]:
        """List all users with filters"""
        query = self.db.query(User)
        
        # Apply filters
        if role:
            query = query.filter(User.role == role)
        
        if plan:
            query = query.filter(User.plan == plan)
        
        if status == "active":
            query = query.filter(User.is_active == True)
        elif status == "inactive":
            query = query.filter(User.is_active == False)
        
        if search:
            query = query.filter(
                (User.name.ilike(f"%{search}%")) |
                (User.email.ilike(f"%{search}%")) |
                (User.phone.ilike(f"%{search}%"))
            )
        
        # Get total count
        total = query.count()
        
        # Get paginated results
        users = query.order_by(desc(User.created_at)).offset((page - 1) * limit).limit(limit).all()
        
        # Get additional stats for each user
        result = []
        for user in users:
            # Get subscription
            subscription = self.db.query(Subscription).filter(
                Subscription.user_id == user.id,
                Subscription.status == 'active'
            ).first()
            
            # Get session count
            session_count = self.db.query(ChatSession).filter(
                ChatSession.user_id == user.id
            ).count()
            
            # Get message count
            message_count = self.db.query(Message).join(
                ChatSession, Message.session_id == ChatSession.id
            ).filter(
                ChatSession.user_id == user.id
            ).count()
            
            # Get file count
            from app.models.file import File
            file_count = self.db.query(File).filter(
                File.user_id == user.id
            ).count()
            
            # Get total spent
            total_spent = self.db.query(func.sum(Invoice.amount)).filter(
                Invoice.user_id == user.id,
                Invoice.status == 'paid'
            ).scalar() or 0
            
            result.append({
                "id": str(user.id),
                "user_id": user.user_id,
                "name": user.name,
                "email": user.email,
                "phone": user.phone,
                "image": user.image,
                "role": user.role.value if hasattr(user.role, 'value') else user.role,
                "plan": user.plan.value if hasattr(user.plan, 'value') else user.plan,
                "status": "active" if user.is_active else "inactive",
                "is_verified": user.is_verified,
                "joined_at": user.created_at.isoformat(),
                "last_active": user.last_active.isoformat() if user.last_active else None,
                "subscription": {
                    "plan": subscription.plan if subscription else None,
                    "status": subscription.status if subscription else None,
                    "expiry_date": subscription.expiry_date.isoformat() if subscription else None
                } if subscription else None,
                "total_sessions": session_count,
                "total_messages": message_count,
                "total_files": file_count,
                "total_spent": float(total_spent)
            })
        
        return {
            "users": result,
            "pagination": {
                "page": page,
                "limit": limit,
                "total": total,
                "pages": (total + limit - 1) // limit
            }
        }
    
    async def get_user_details(self, user_id: str) -> Dict[str, Any]:
        """Get detailed user information"""
        user = self.db.query(User).filter(User.id == user_id).first()
        
        if not user:
            raise NotFoundError("User not found")
        
        # Get subscriptions
        subscriptions = self.db.query(Subscription).filter(
            Subscription.user_id == user.id
        ).order_by(desc(Subscription.created_at)).all()
        
        # Get sessions
        sessions = self.db.query(ChatSession).filter(
            ChatSession.user_id == user.id
        ).order_by(desc(ChatSession.created_at)).limit(10).all()
        
        # Get invoices
        invoices = self.db.query(Invoice).filter(
            Invoice.user_id == user.id
        ).order_by(desc(Invoice.created_at)).limit(10).all()
        
        # Get feedback
        feedbacks = self.db.query(Feedback).filter(
            Feedback.user_id == user.id
        ).order_by(desc(Feedback.created_at)).limit(10).all()
        
        # Calculate stats
        total_sessions = self.db.query(ChatSession).filter(
            ChatSession.user_id == user.id
        ).count()
        
        total_messages = self.db.query(Message).join(
            ChatSession, Message.session_id == ChatSession.id
        ).filter(
            ChatSession.user_id == user.id
        ).count()
        
        from app.models.file import File
        total_files = self.db.query(File).filter(
            File.user_id == user.id
        ).count()
        
        total_spent = self.db.query(func.sum(Invoice.amount)).filter(
            Invoice.user_id == user.id,
            Invoice.status == 'paid'
        ).scalar() or 0
        
        return {
            "user": {
                "id": str(user.id),
                "user_id": user.user_id,
                "name": user.name,
                "email": user.email,
                "phone": user.phone,
                "image": user.image,
                "role": user.role.value if hasattr(user.role, 'value') else user.role,
                "plan": user.plan.value if hasattr(user.plan, 'value') else user.plan,
                "is_active": user.is_active,
                "is_verified": user.is_verified,
                "created_at": user.created_at.isoformat(),
                "last_active": user.last_active.isoformat() if user.last_active else None,
                "preferences": user.preferences
            },
            "stats": {
                "total_sessions": total_sessions,
                "total_messages": total_messages,
                "total_files": total_files,
                "total_spent": float(total_spent)
            },
            "subscriptions": [
                {
                    "id": sub.subscription_id,
                    "plan": sub.plan,
                    "status": sub.status,
                    "start_date": sub.start_date.isoformat(),
                    "expiry_date": sub.expiry_date.isoformat(),
                    "auto_renew": sub.auto_renew
                }
                for sub in subscriptions
            ],
            "recent_sessions": [
                {
                    "session_id": s.session_id,
                    "name": s.name,
                    "type": s.type,
                    "created_at": s.created_at.isoformat(),
                    "message_count": s.message_count
                }
                for s in sessions
            ],
            "recent_invoices": [
                {
                    "id": inv.invoice_id,
                    "amount": inv.amount,
                    "status": inv.status,
                    "paid_at": inv.paid_at.isoformat() if inv.paid_at else None,
                    "created_at": inv.created_at.isoformat()
                }
                for inv in invoices
            ],
            "recent_feedback": [
                {
                    "id": str(f.id),
                    "rating": f.rating,
                    "feedback": f.feedback_text,
                    "created_at": f.created_at.isoformat()
                }
                for f in feedbacks
            ]
        }
    
    async def update_user_status(
        self, 
        user_id: str, 
        status: str, 
        reason: Optional[str] = None
    ) -> Dict[str, Any]:
        """Update user status"""
        user = self.db.query(User).filter(User.id == user_id).first()
        
        if not user:
            raise NotFoundError("User not found")
        
        # Update status
        if status == "active":
            user.is_active = True
        elif status == "suspended":
            user.is_active = False
        elif status == "banned":
            user.is_active = False
            # You might want to add a banned flag
        else:
            raise ValidationError(f"Invalid status: {status}")
        
        # Add note (you'd need a UserNote model for this)
        if reason:
            logger.info(f"User {user_id} status changed to {status}: {reason}")
        
        self.db.commit()
        
        return {
            "user_id": user.user_id,
            "status": status,
            "updated_at": datetime.utcnow().isoformat()
        }
    
    async def list_subscriptions(
        self,
        status: Optional[str] = None,
        plan: Optional[str] = None,
        page: int = 1,
        limit: int = 20
    ) -> Dict[str, Any]:
        """List all subscriptions"""
        query = self.db.query(Subscription).join(User)
        
        if status:
            query = query.filter(Subscription.status == status)
        
        if plan:
            query = query.filter(Subscription.plan == plan)
        
        total = query.count()
        subscriptions = query.order_by(desc(Subscription.created_at)).offset((page - 1) * limit).limit(limit).all()
        
        # Calculate summary
        active_count = self.db.query(Subscription).filter(Subscription.status == 'active').count()
        total_revenue = self.db.query(func.sum(Invoice.amount)).filter(Invoice.status == 'paid').scalar() or 0
        
        by_plan = self.db.query(
            Subscription.plan,
            func.count(Subscription.id).label('count')
        ).group_by(Subscription.plan).all()
        
        expiring_soon = self.db.query(Subscription).filter(
            Subscription.status == 'active',
            Subscription.expiry_date <= datetime.utcnow() + timedelta(days=7),
            Subscription.expiry_date > datetime.utcnow()
        ).count()
        
        overdue = self.db.query(Subscription).filter(
            Subscription.status == 'active',
            Subscription.expiry_date < datetime.utcnow()
        ).count()
        
        return {
            "subscriptions": [
                {
                    "id": sub.subscription_id,
                    "user_id": sub.user.user_id,
                    "user_name": sub.user.name,
                    "user_email": sub.user.email,
                    "plan": sub.plan,
                    "amount": sub.price,
                    "currency": sub.currency,
                    "status": sub.status,
                    "start_date": sub.start_date.isoformat(),
                    "expiry_date": sub.expiry_date.isoformat(),
                    "auto_renew": sub.auto_renew,
                    "payment_method": sub.payment_method
                }
                for sub in subscriptions
            ],
            "summary": {
                "total_active": active_count,
                "total_revenue": float(total_revenue),
                "by_plan": {plan or "unknown": count for plan, count in by_plan},
                "expiring_soon": expiring_soon,
                "overdue": overdue
            },
            "pagination": {
                "page": page,
                "limit": limit,
                "total": total,
                "pages": (total + limit - 1) // limit
            }
        }
    
    async def send_broadcast(
        self,
        title: str,
        message: str,
        target_type: str,
        target_plans: Optional[List[str]] = None,
        scheduled_for: Optional[str] = None
    ) -> Dict[str, Any]:
        """Send broadcast message to users"""
        # Build user query based on target
        query = self.db.query(User).filter(User.is_active == True)
        
        if target_type == "plan" and target_plans:
            query = query.filter(User.plan.in_(target_plans))
        elif target_type == "all":
            pass  # All active users
        elif target_type == "free":
            query = query.filter(User.plan == 'free')
        elif target_type == "pro":
            query = query.filter(User.plan == 'pro')
        elif target_type == "enterprise":
            query = query.filter(User.plan == 'enterprise')
        
        user_count = query.count()
        
        # In a real implementation, you'd create a Broadcast model and queue emails
        broadcast_id = f"bc_{uuid.uuid4().hex[:8]}"
        
        logger.info(f"Broadcast {broadcast_id} created for {user_count} users")
        
        # Schedule if needed
        if scheduled_for:
            scheduled_time = datetime.fromisoformat(scheduled_for.replace('Z', '+00:00'))
            logger.info(f"Broadcast scheduled for {scheduled_time}")
        
        return {
            "broadcast_id": broadcast_id,
            "status": "scheduled" if scheduled_for else "sent",
            "estimated_recipients": user_count,
            "scheduled_for": scheduled_for,
            "created_at": datetime.utcnow().isoformat()
        }
    
    async def get_feedback(
        self,
        page: int = 1,
        limit: int = 20,
        processed: Optional[bool] = None
    ) -> Dict[str, Any]:
        """Get user feedback"""
        query = self.db.query(Feedback)
        
        if processed is not None:
            query = query.filter(Feedback.is_processed == processed)
        
        total = query.count()
        feedbacks = query.order_by(desc(Feedback.created_at)).offset((page - 1) * limit).limit(limit).all()
        
        # Calculate average rating
        avg_rating = self.db.query(func.avg(Feedback.rating)).scalar() or 0
        
        # Rating distribution
        rating_dist = {}
        for i in range(1, 6):
            count = self.db.query(Feedback).filter(Feedback.rating == i).count()
            rating_dist[str(i)] = count
        
        return {
            "feedback": [
                {
                    "id": str(f.id),
                    "user_id": f.user.user_id if f.user else None,
                    "user_name": f.user.name if f.user else "Anonymous",
                    "rating": f.rating,
                    "feedback": f.feedback_text,
                    "type": f.feedback_type,
                    "tags": f.tags,
                    "created_at": f.created_at.isoformat(),
                    "is_processed": f.is_processed
                }
                for f in feedbacks
            ],
            "summary": {
                "total": total,
                "average_rating": float(avg_rating),
                "rating_distribution": rating_dist
            },
            "pagination": {
                "page": page,
                "limit": limit,
                "total": total,
                "pages": (total + limit - 1) // limit
            }
        }
    
    async def _get_recent_activities(self, limit: int = 10) -> List[Dict[str, Any]]:
        """Get recent activities for dashboard"""
        activities = []
        
        # Recent user registrations
        recent_users = self.db.query(User).order_by(desc(User.created_at)).limit(5).all()
        for user in recent_users:
            activities.append({
                "type": "new_user",
                "user": {
                    "id": str(user.id),
                    "name": user.name,
                    "email": user.email
                },
                "timestamp": user.created_at.isoformat()
            })
        
        # Recent subscriptions
        recent_subs = self.db.query(Subscription).order_by(desc(Subscription.created_at)).limit(5).all()
        for sub in recent_subs:
            user = self.db.query(User).filter(User.id == sub.user_id).first()
            if user:
                activities.append({
                    "type": "new_subscription",
                    "user": {
                        "id": str(user.id),
                        "name": user.name
                    },
                    "plan": sub.plan,
                    "timestamp": sub.created_at.isoformat()
                })
        
        # Recent feedback
        recent_feedback = self.db.query(Feedback).order_by(desc(Feedback.created_at)).limit(5).all()
        for fb in recent_feedback:
            user = self.db.query(User).filter(User.id == fb.user_id).first() if fb.user_id else None
            activities.append({
                "type": "feedback",
                "user": {
                    "id": str(user.id) if user else None,
                    "name": user.name if user else "Anonymous"
                },
                "rating": fb.rating,
                "timestamp": fb.created_at.isoformat()
            })
        
        # Sort by timestamp and limit
        activities.sort(key=lambda x: x["timestamp"], reverse=True)
        return activities[:limit]
    
    async def _get_system_alerts(self) -> List[Dict[str, Any]]:
        """Get system alerts for dashboard"""
        alerts = []
        
        # Check database connections
        try:
            self.db.execute("SELECT 1").scalar()
        except Exception as e:
            alerts.append({
                "type": "error",
                "message": f"Database connection issue: {str(e)}",
                "timestamp": datetime.utcnow().isoformat()
            })
        
        # Check Redis connection
        if self.redis:
            try:
                self.redis.ping()
            except Exception as e:
                alerts.append({
                    "type": "warning",
                    "message": f"Redis connection issue: {str(e)}",
                    "timestamp": datetime.utcnow().isoformat()
                })
        
        # Check storage
        from app.core.storage import storage_service
        try:
            # You could add a storage health check here
            pass
        except Exception as e:
            alerts.append({
                "type": "warning",
                "message": f"Storage issue: {str(e)}",
                "timestamp": datetime.utcnow().isoformat()
            })
        
        # Check for expiring subscriptions
        expiring_count = self.db.query(Subscription).filter(
            Subscription.status == 'active',
            Subscription.expiry_date <= datetime.utcnow() + timedelta(days=7),
            Subscription.expiry_date > datetime.utcnow()
        ).count()
        
        if expiring_count > 0:
            alerts.append({
                "type": "info",
                "message": f"{expiring_count} subscriptions expiring in the next 7 days",
                "timestamp": datetime.utcnow().isoformat()
            })
        
        # Check for failed payments
        failed_payments = self.db.query(Invoice).filter(
            Invoice.status == 'failed',
            Invoice.created_at >= datetime.utcnow() - timedelta(days=1)
        ).count()
        
        if failed_payments > 0:
            alerts.append({
                "type": "warning",
                "message": f"{failed_payments} failed payments in the last 24 hours",
                "timestamp": datetime.utcnow().isoformat()
            })
        
        return alerts
    
    async def _calculate_retention(self) -> Dict[str, float]:
        """Calculate user retention rates"""
        # Day 1 retention
        day1_users = self.db.query(User).filter(
            User.created_at <= datetime.utcnow() - timedelta(days=1)
        ).count()
        
        day1_active = self.db.query(User).filter(
            User.created_at <= datetime.utcnow() - timedelta(days=1),
            User.last_active >= datetime.utcnow() - timedelta(days=1)
        ).count()
        
        day1_retention = (day1_active / day1_users * 100) if day1_users > 0 else 0
        
        # Day 7 retention
        day7_users = self.db.query(User).filter(
            User.created_at <= datetime.utcnow() - timedelta(days=7)
        ).count()
        
        day7_active = self.db.query(User).filter(
            User.created_at <= datetime.utcnow() - timedelta(days=7),
            User.last_active >= datetime.utcnow() - timedelta(days=7)
        ).count()
        
        day7_retention = (day7_active / day7_users * 100) if day7_users > 0 else 0
        
        # Day 30 retention
        day30_users = self.db.query(User).filter(
            User.created_at <= datetime.utcnow() - timedelta(days=30)
        ).count()
        
        day30_active = self.db.query(User).filter(
            User.created_at <= datetime.utcnow() - timedelta(days=30),
            User.last_active >= datetime.utcnow() - timedelta(days=30)
        ).count()
        
        day30_retention = (day30_active / day30_users * 100) if day30_users > 0 else 0
        
        return {
            "day1": round(day1_retention, 2),
            "day7": round(day7_retention, 2),
            "day30": round(day30_retention, 2)
        }