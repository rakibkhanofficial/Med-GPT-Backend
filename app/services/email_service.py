"""
Email sending service
"""
import aiosmtplib
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
from typing import Dict, Any, Optional
from jinja2 import Environment, FileSystemLoader
import os

from app.core.config import settings

class EmailService:
    """Email service for sending various emails"""
    
    def __init__(self):
        self.smtp_host = settings.SMTP_HOST
        self.smtp_port = settings.SMTP_PORT
        self.smtp_user = settings.SMTP_USER
        self.smtp_password = settings.SMTP_PASSWORD
        self.from_email = settings.SMTP_FROM
        
        # Setup Jinja2 template environment
        template_dir = os.path.join(os.path.dirname(__file__), "../../templates/email")
        self.jinja_env = Environment(
            loader=FileSystemLoader(template_dir),
            autoescape=True
        )
    
    async def send_email(
        self,
        to_email: str,
        subject: str,
        template_name: str,
        template_data: Dict[str, Any]
    ) -> bool:
        """
        Send email using template
        
        Args:
            to_email: Recipient email
            subject: Email subject
            template_name: Template name (without .html)
            template_data: Data for template
            
        Returns:
            True if sent successfully
        """
        try:
            # Render template
            template = self.jinja_env.get_template(f"{template_name}.html")
            html_content = template.render(**template_data)
            
            # Create message
            msg = MIMEMultipart('alternative')
            msg['Subject'] = subject
            msg['From'] = self.from_email
            msg['To'] = to_email
            
            # Attach HTML content
            msg.attach(MIMEText(html_content, 'html'))
            
            # Send email
            await aiosmtplib.send(
                msg,
                hostname=self.smtp_host,
                port=self.smtp_port,
                username=self.smtp_user,
                password=self.smtp_password,
                use_tls=True
            )
            
            return True
            
        except Exception as e:
            print(f"Failed to send email: {e}")
            return False
    
    async def send_verification_email(
        self,
        to_email: str,
        token: str,
        name: str
    ) -> bool:
        """Send email verification email"""
        verification_url = f"{settings.FRONTEND_URL}/verify-email?token={token}"
        
        return await self.send_email(
            to_email=to_email,
            subject="Verify your MedGPT account",
            template_name="verification",
            template_data={
                "name": name,
                "verification_url": verification_url
            }
        )
    
    async def send_password_reset_email(
        self,
        to_email: str,
        token: str,
        name: str
    ) -> bool:
        """Send password reset email"""
        reset_url = f"{settings.FRONTEND_URL}/reset-password?token={token}"
        
        return await self.send_email(
            to_email=to_email,
            subject="Reset your MedGPT password",
            template_name="password_reset",
            template_data={
                "name": name,
                "reset_url": reset_url
            }
        )
    
    async def send_welcome_email(self, to_email: str, name: str) -> bool:
        """Send welcome email"""
        return await self.send_email(
            to_email=to_email,
            subject="Welcome to MedGPT!",
            template_name="welcome",
            template_data={
                "name": name,
                "dashboard_url": f"{settings.FRONTEND_URL}/dashboard"
            }
        )
    
    async def send_subscription_reminder(
        self,
        to_email: str,
        name: str,
        plan: str,
        expiry_date
    ) -> bool:
        """Send subscription renewal reminder"""
        return await self.send_email(
            to_email=to_email,
            subject="Your MedGPT subscription is expiring soon",
            template_name="subscription_reminder",
            template_data={
                "name": name,
                "plan": plan,
                "expiry_date": expiry_date.strftime("%B %d, %Y"),
                "renewal_url": f"{settings.FRONTEND_URL}/subscription"
            }
        )