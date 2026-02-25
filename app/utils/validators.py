"""
Validation utilities
"""
import re
import os
from typing import List, Optional, Tuple
from fastapi import UploadFile, HTTPException
from PIL import Image
import magic

from app.core.config import settings

def validate_email(email: str) -> bool:
    """
    Validate email format
    
    Args:
        email: Email address to validate
    
    Returns:
        True if valid, False otherwise
    """
    pattern = r'^[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}$'
    return bool(re.match(pattern, email))

def validate_phone(phone: str) -> bool:
    """
    Validate Bangladesh phone number
    
    Args:
        phone: Phone number to validate
    
    Returns:
        True if valid, False otherwise
    """
    # Bangladesh phone numbers: +8801XXXXXXXXX or 01XXXXXXXXX
    pattern = r'^(\+?8801|01)[3-9]\d{8}$'
    return bool(re.match(pattern, phone))

def validate_password(password: str) -> Tuple[bool, Optional[str]]:
    """
    Validate password strength
    
    Args:
        password: Password to validate
    
    Returns:
        Tuple[bool, Optional[str]]: (is_valid, error_message)
    """
    if len(password) < 8:
        return False, "Password must be at least 8 characters long"
    
    if not re.search(r'[A-Z]', password):
        return False, "Password must contain at least one uppercase letter"
    
    if not re.search(r'[a-z]', password):
        return False, "Password must contain at least one lowercase letter"
    
    if not re.search(r'[0-9]', password):
        return False, "Password must contain at least one number"
    
    if not re.search(r'[!@#$%^&*(),.?":{}|<>]', password):
        return False, "Password must contain at least one special character"
    
    return True, None

def validate_file_size(file_size: int, user_plan: str = "free") -> bool:
    """
    Validate file size based on user plan
    
    Args:
        file_size: File size in bytes
        user_plan: User's subscription plan
    
    Returns:
        True if within limits, False otherwise
    """
    limits = {
        "guest": settings.MAX_FILE_SIZE_GUEST,
        "free": settings.MAX_FILE_SIZE_FREE,
        "pro": settings.MAX_FILE_SIZE_PRO,
        "enterprise": settings.MAX_FILE_SIZE_ENTERPRISE
    }
    
    max_size = limits.get(user_plan, settings.MAX_FILE_SIZE_FREE)
    return file_size <= max_size

def validate_file_extension(filename: str) -> bool:
    """
    Validate file extension against allowed types
    
    Args:
        filename: Name of the file
    
    Returns:
        True if allowed, False otherwise
    """
    ext = os.path.splitext(filename)[1].lower()
    return ext in settings.ALLOWED_EXTENSIONS

async def validate_image(file: UploadFile) -> Tuple[bool, Optional[str]]:
    """
    Validate image file
    
    Args:
        file: Uploaded file
    
    Returns:
        Tuple[bool, Optional[str]]: (is_valid, error_message)
    """
    try:
        # Check mime type
        content = await file.read(1024)
        mime = magic.from_buffer(content, mime=True)
        
        if not mime.startswith('image/'):
            return False, "File is not an image"
        
        # Check image can be opened
        file.file.seek(0)
        img = Image.open(file.file)
        img.verify()
        
        # Reset file position
        await file.seek(0)
        
        return True, None
        
    except Exception as e:
        return False, f"Invalid image file: {str(e)}"
    finally:
        await file.seek(0)

async def validate_pdf(file: UploadFile) -> Tuple[bool, Optional[str]]:
    """
    Validate PDF file
    
    Args:
        file: Uploaded file
    
    Returns:
        Tuple[bool, Optional[str]]: (is_valid, error_message)
    """
    try:
        # Check mime type
        content = await file.read(1024)
        mime = magic.from_buffer(content, mime=True)
        
        if mime != 'application/pdf':
            return False, "File is not a PDF"
        
        # Check PDF header
        if not content.startswith(b'%PDF'):
            return False, "Invalid PDF format"
        
        await file.seek(0)
        return True, None
        
    except Exception as e:
        return False, f"Invalid PDF file: {str(e)}"
    finally:
        await file.seek(0)

def sanitize_filename(filename: str) -> str:
    """
    Sanitize filename to prevent path traversal
    
    Args:
        filename: Original filename
    
    Returns:
        Sanitized filename
    """
    # Remove path separators
    filename = filename.replace('/', '_').replace('\\', '_')
    
    # Remove any leading dots
    filename = filename.lstrip('.')
    
    # Limit length
    if len(filename) > 255:
        name, ext = os.path.splitext(filename)
        filename = name[:250] + ext
    
    return filename