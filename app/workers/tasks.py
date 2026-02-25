"""
Background tasks using Celery
"""
from celery import Celery
from celery.schedules import crontab
from datetime import datetime, timedelta
import asyncio
import logging
from typing import Dict, Any, Optional
from app.workers.celery_app import celery_app  # Import from celery_app instead

from app.core.config import settings
from app.core.database import SessionLocal
from app.core.storage import storage_service
from app.services.email_service import EmailService
from app.services.gemini_service import GeminiService
from app.services.file_service import FileService
from app.models.user import User
from app.models.file import File
from app.models.session import Session
from app.models.subscription import Subscription

# Configure logging
logger = logging.getLogger(__name__)

# Create Celery app
# celery_app = Celery(
#     "medgpt",
#     broker=f"redis://{settings.REDIS_HOST}:{settings.REDIS_PORT}/1",
#     backend=f"redis://{settings.REDIS_HOST}:{settings.REDIS_PORT}/2",
#     include=["app.workers.tasks"]
# )

# Configure Celery
celery_app.conf.update(
    task_serializer="json",
    accept_content=["json"],
    result_serializer="json",
    timezone="UTC",
    enable_utc=True,
    task_track_started=True,
    task_time_limit=30 * 60,  # 30 minutes
    task_soft_time_limit=25 * 60,  # 25 minutes
    worker_max_tasks_per_child=200,
    worker_prefetch_multiplier=1,
    beat_schedule={
        "cleanup-temp-files": {
            "task": "app.workers.tasks.cleanup_temp_files_task",
            "schedule": crontab(hour=0, minute=0),  # Daily at midnight
        },
        "update-user-stats": {
            "task": "app.workers.tasks.update_user_stats_task",
            "schedule": crontab(hour=1, minute=0),  # Daily at 1 AM
        },
        "process-expired-subscriptions": {
            "task": "app.workers.tasks.process_expired_subscriptions",
            "schedule": crontab(hour=2, minute=0),  # Daily at 2 AM
        },
        "send-subscription-reminders": {
            "task": "app.workers.tasks.send_subscription_reminders",
            "schedule": crontab(hour=9, minute=0),  # Daily at 9 AM
        }
    }
)

def get_db_session():
    """Get database session for task"""
    return SessionLocal()

@celery_app.task(bind=True, max_retries=3)
def send_email_task(
    self,
    to_email: str,
    subject: str,
    template_name: str,
    template_data: Dict[str, Any]
):
    """
    Send email asynchronously
    
    Args:
        to_email: Recipient email
        subject: Email subject
        template_name: Template name
        template_data: Template data
    """
    try:
        email_service = EmailService()
        loop = asyncio.new_event_loop()
        asyncio.set_event_loop(loop)
        
        result = loop.run_until_complete(
            email_service.send_email(
                to_email=to_email,
                subject=subject,
                template_name=template_name,
                template_data=template_data
            )
        )
        
        logger.info(f"Email sent to {to_email}: {subject}")
        return result
        
    except Exception as e:
        logger.error(f"Failed to send email: {e}")
        self.retry(countdown=60 * 5, exc=e)  # Retry after 5 minutes

@celery_app.task(bind=True, max_retries=2)
def process_image_task(
    self,
    file_path: str,
    file_id: str,
    operations: list = None
):
    """
    Process image (generate thumbnail, analyze, etc.)
    
    Args:
        file_path: Path to image file
        file_id: File ID
        operations: List of operations to perform
    """
    try:
        from PIL import Image
        import os
        
        results = {}
        
        if not operations:
            operations = ["thumbnail"]
        
        # Generate thumbnail
        if "thumbnail" in operations:
            img = Image.open(file_path)
            img.thumbnail((300, 300))
            
            thumb_path = file_path.replace('.', '_thumb.')
            img.save(thumb_path, "JPEG", quality=85)
            
            results["thumbnail"] = thumb_path
        
        # Analyze image with Gemini
        if "analyze" in operations:
            gemini = GeminiService()
            loop = asyncio.new_event_loop()
            asyncio.set_event_loop(loop)
            
            analysis = loop.run_until_complete(
                gemini.analyze_image(file_path)
            )
            
            results["analysis"] = analysis
        
        logger.info(f"Processed image {file_id}: {list(results.keys())}")
        return results
        
    except Exception as e:
        logger.error(f"Failed to process image {file_id}: {e}")
        self.retry(countdown=60, exc=e)

@celery_app.task
def cleanup_temp_files_task():
    """Clean up temporary files older than 24 hours"""
    try:
        loop = asyncio.new_event_loop()
        asyncio.set_event_loop(loop)
        
        # Clean up storage temp files
        loop.run_until_complete(
            storage_service.cleanup_temp_files(hours=24)
        )
        
        # Clean up database temp file records
        db = get_db_session()
        try:
            cutoff = datetime.utcnow() - timedelta(hours=24)
            
            temp_files = db.query(File).filter(
                File.is_temp == True,
                File.created_at < cutoff
            ).all()
            
            for file in temp_files:
                # Delete from storage
                loop.run_until_complete(
                    storage_service.delete_file(file.file_path)
                )
                
                # Delete from database
                db.delete(file)
            
            db.commit()
            logger.info(f"Cleaned up {len(temp_files)} temp files")
            
        finally:
            db.close()
            
    except Exception as e:
        logger.error(f"Failed to clean up temp files: {e}")

@celery_app.task
def generate_thumbnail_task(file_id: str, file_path: str):
    """
    Generate thumbnail for an image
    
    Args:
        file_id: File ID
        file_path: Path to image file
    """
    try:
        from PIL import Image
        import os
        
        db = get_db_session()
        try:
            # Generate thumbnail
            img = Image.open(file_path)
            img.thumbnail((200, 200))
            
            # Save thumbnail
            thumb_filename = f"thumb_{os.path.basename(file_path)}"
            thumb_dir = os.path.dirname(file_path)
            thumb_path = os.path.join(thumb_dir, thumb_filename)
            img.save(thumb_path, "JPEG", quality=85)
            
            # Update file record
            file = db.query(File).filter(File.file_id == file_id).first()
            if file:
                thumb_url = file.file_url.replace(
                    os.path.basename(file_path),
                    thumb_filename
                )
                file.thumbnail_url = thumb_url
                db.commit()
                
            logger.info(f"Generated thumbnail for {file_id}")
            
        finally:
            db.close()
            
    except Exception as e:
        logger.error(f"Failed to generate thumbnail for {file_id}: {e}")

@celery_app.task
def update_user_stats_task():
    """Update user statistics"""
    try:
        db = get_db_session()
        try:
            from sqlalchemy import func
            
            # Get all users
            users = db.query(User).all()
            
            for user in users:
                # Count sessions
                session_count = db.query(Session).filter(
                    Session.user_id == user.id
                ).count()
                
                # Count messages
                from app.models.message import Message
                message_count = db.query(Message).join(
                    Session, Message.session_id == Session.id
                ).filter(
                    Session.user_id == user.id
                ).count()
                
                # Count files
                file_count = db.query(File).filter(
                    File.user_id == user.id
                ).count()
                
                # Update user stats
                user.total_sessions = session_count
                user.total_messages = message_count
                user.total_files = file_count
            
            db.commit()
            logger.info(f"Updated stats for {len(users)} users")
            
        finally:
            db.close()
            
    except Exception as e:
        logger.error(f"Failed to update user stats: {e}")

@celery_app.task
def process_expired_subscriptions():
    """Process expired subscriptions"""
    try:
        db = get_db_session()
        try:
            from datetime import datetime
            
            # Find expired active subscriptions
            expired = db.query(Subscription).filter(
                Subscription.status == "active",
                Subscription.expiry_date < datetime.utcnow()
            ).all()
            
            for sub in expired:
                sub.status = "expired"
                
                # Update user plan to free
                user = db.query(User).filter(User.id == sub.user_id).first()
                if user:
                    user.plan = "free"
                
                logger.info(f"Subscription {sub.id} expired")
            
            db.commit()
            logger.info(f"Processed {len(expired)} expired subscriptions")
            
        finally:
            db.close()
            
    except Exception as e:
        logger.error(f"Failed to process expired subscriptions: {e}")

@celery_app.task
def send_subscription_reminders():
    """Send subscription renewal reminders"""
    try:
        db = get_db_session()
        email_service = EmailService()
        loop = asyncio.new_event_loop()
        asyncio.set_event_loop(loop)
        
        try:
            from datetime import datetime, timedelta
            
            # Find subscriptions expiring in 7 days
            expiry_threshold = datetime.utcnow() + timedelta(days=7)
            
            expiring_soon = db.query(Subscription).filter(
                Subscription.status == "active",
                Subscription.auto_renew == True,
                Subscription.expiry_date <= expiry_threshold,
                Subscription.expiry_date > datetime.utcnow()
            ).all()
            
            for sub in expiring_soon:
                user = db.query(User).filter(User.id == sub.user_id).first()
                if user:
                    # Send reminder email
                    loop.run_until_complete(
                        email_service.send_subscription_reminder(
                            user.email,
                            user.name,
                            sub.plan,
                            sub.expiry_date
                        )
                    )
                    
                    logger.info(f"Sent renewal reminder to {user.email}")
            
            logger.info(f"Sent {len(expiring_soon)} subscription reminders")
            
        finally:
            db.close()
            loop.close()
            
    except Exception as e:
        logger.error(f"Failed to send subscription reminders: {e}")

@celery_app.task
def process_webhook_task(webhook_type: str, payload: Dict[str, Any]):
    """
    Process webhook from external services
    
    Args:
        webhook_type: Type of webhook (payment, auth, etc.)
        payload: Webhook payload
    """
    try:
        logger.info(f"Processing webhook: {webhook_type}")
        
        if webhook_type == "bkash_payment":
            return process_bkash_webhook(payload)
        elif webhook_type == "sslcommerz_payment":
            return process_sslcommerz_webhook(payload)
        elif webhook_type == "stripe_payment":
            return process_stripe_webhook(payload)
        else:
            logger.warning(f"Unknown webhook type: {webhook_type}")
            
    except Exception as e:
        logger.error(f"Failed to process webhook: {e}")

def process_bkash_webhook(payload: Dict[str, Any]):
    """Process bKash payment webhook"""
    db = get_db_session()
    try:
        transaction_id = payload.get("trxID")
        amount = payload.get("amount")
        status = payload.get("transactionStatus")
        
        if status == "Completed":
            # Update invoice status
            from app.models.subscription import Invoice
            invoice = db.query(Invoice).filter(
                Invoice.transaction_id == transaction_id
            ).first()
            
            if invoice:
                invoice.status = "paid"
                invoice.paid_at = datetime.utcnow()
                db.commit()
                
                logger.info(f"bKash payment completed: {transaction_id}")
        
        return {"status": "processed"}
        
    finally:
        db.close()

def process_sslcommerz_webhook(payload: Dict[str, Any]):
    """Process SSLCommerz payment webhook"""
    # Implementation
    pass

def process_stripe_webhook(payload: Dict[str, Any]):
    """Process Stripe payment webhook"""
    # Implementation
    pass

@celery_app.task
def generate_daily_report():
    """Generate daily analytics report"""
    try:
        db = get_db_session()
        try:
            from datetime import datetime, timedelta
            from app.services.admin_service import AdminService
            
            yesterday = datetime.utcnow() - timedelta(days=1)
            
            # Get daily stats
            service = AdminService(db)
            stats = service.get_daily_stats(yesterday)
            
            # Store report
            # ... implementation
            
            logger.info(f"Generated daily report for {yesterday.date()}")
            
        finally:
            db.close()
            
    except Exception as e:
        logger.error(f"Failed to generate daily report: {e}")