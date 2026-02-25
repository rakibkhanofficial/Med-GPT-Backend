"""
File management service with fallback for magic library
"""
from sqlalchemy.orm import Session
from datetime import datetime, timedelta
from typing import List, Optional, Dict, Any, Tuple
import uuid
import os
from fastapi import UploadFile
from PIL import Image
import io
import mimetypes

from app.models.user import User
from app.models.file import File
from app.core.storage import storage_service
from app.core.exceptions import NotFoundError, ValidationError, PermissionDeniedError
from app.core.config import settings
from app.utils.validators import validate_file_size, validate_file_extension, sanitize_filename

import logging
logger = logging.getLogger(__name__)

# Try to import magic with fallback
MAGIC_AVAILABLE = False
try:
    import magic
    MAGIC_AVAILABLE = True
    logger.info("python-magic loaded successfully")
except ImportError as e:
    logger.warning(f"python-magic not available: {e}. Using mimetype detection fallback.")
    magic = None
except Exception as e:
    logger.warning(f"Error loading magic: {e}. Using mimetype detection fallback.")
    magic = None

class FileService:
    def __init__(self, db: Session, storage_service, current_user: Optional[User] = None):
        self.db = db
        self.storage = storage_service
        self.current_user = current_user
    
    async def upload_files(
        self,
        files: List[UploadFile],
        session_id: Optional[str] = None,
        is_temp: bool = False
    ) -> Dict[str, List[Dict]]:
        """
        Upload multiple files
        
        Args:
            files: List of files to upload
            session_id: Optional session ID to associate files with
            is_temp: Whether files are temporary
        
        Returns:
            Dictionary with uploaded files info and errors
        """
        uploaded_files = []
        errors = []
        
        for file in files:
            try:
                file_info = await self.upload_single_file(file, session_id, is_temp)
                uploaded_files.append(file_info)
            except ValidationError as e:
                logger.error(f"Validation failed for file {file.filename}: {e}")
                errors.append({
                    "filename": file.filename,
                    "error": str(e)
                })
            except Exception as e:
                logger.error(f"Failed to upload file {file.filename}: {e}")
                errors.append({
                    "filename": file.filename,
                    "error": "Internal server error"
                })
        
        result = {"files": uploaded_files}
        if errors:
            result["errors"] = errors
        
        return result
    
    async def upload_single_file(
        self,
        file: UploadFile,
        session_id: Optional[str] = None,
        is_temp: bool = False
    ) -> Dict[str, Any]:
        """
        Upload a single file
        
        Args:
            file: File to upload
            session_id: Optional session ID to associate file with
            is_temp: Whether file is temporary
        
        Returns:
            Dictionary with file information
        
        Raises:
            ValidationError: If file validation fails
        """
        
        # Validate file
        if not file or not file.filename:
            raise ValidationError("No file provided")
        
        # Check file size based on user plan
        user_plan = self.current_user.plan if self.current_user else "guest"
        file_size = 0
        
        # Read file content to check size
        content = await file.read()
        file_size = len(content)
        
        # Reset file position
        await file.seek(0)
        
        if not validate_file_size(file_size, user_plan):
            max_size = getattr(settings, f"MAX_FILE_SIZE_{user_plan.upper()}", 5 * 1024 * 1024)
            max_size_mb = max_size // (1024 * 1024)
            raise ValidationError(f"File too large. Max size: {max_size_mb}MB")
        
        # Validate file extension
        if not validate_file_extension(file.filename):
            raise ValidationError(f"Unsupported file type: {file.filename}")
        
        # Determine file type
        file_type = await self._get_file_type(file)
        
        # Save file to storage
        user_id = str(self.current_user.id) if self.current_user else None
        file_path, file_url, file_size = await self.storage.save_file(
            file, 
            user_id=user_id,
            session_id=session_id,
            is_temp=is_temp
        )
        
        # Create file record in database
        file_id = str(uuid.uuid4())
        db_file = File(
            id=uuid.UUID(file_id),
            file_id=f"file_{file_id[:8]}",
            user_id=self.current_user.id if self.current_user else None,
            session_id=session_id,
            filename=os.path.basename(file_path),
            original_name=sanitize_filename(file.filename),
            file_path=file_path,
            file_url=file_url,
            file_size=file_size,
            mime_type=file.content_type or "application/octet-stream",
            file_type=file_type,
            is_temp=is_temp,
            created_at=datetime.utcnow(),
            expires_at=datetime.utcnow() + timedelta(days=1) if is_temp else None
        )
        
        self.db.add(db_file)
        self.db.commit()
        self.db.refresh(db_file)
        
        # Generate thumbnail for images
        thumbnail_url = None
        if file_type == "image" and file_size < 10 * 1024 * 1024:  # Only for images < 10MB
            try:
                thumbnail_url = await self._generate_thumbnail(file_path, db_file.file_id)
                if thumbnail_url:
                    db_file.thumbnail_url = thumbnail_url
                    self.db.commit()
            except Exception as e:
                logger.error(f"Failed to generate thumbnail: {e}")
        
        logger.info(f"File uploaded: {db_file.filename} (ID: {db_file.file_id})")
        
        return {
            "file_id": db_file.file_id,
            "filename": db_file.original_name,
            "url": db_file.file_url,
            "thumbnail_url": db_file.thumbnail_url,
            "size": db_file.file_size,
            "mime_type": db_file.mime_type,
            "file_type": db_file.file_type,
            "uploaded_at": db_file.created_at.isoformat()
        }
    
    async def get_file_metadata(self, file_id: str) -> Optional[Dict]:
        """
        Get file metadata
        
        Args:
            file_id: File ID
        
        Returns:
            Dictionary with file metadata or None if not found
        
        Raises:
            PermissionDeniedError: If user doesn't have access
        """
        file = self.db.query(File).filter(File.file_id == file_id).first()
        
        if not file:
            return None
        
        # Check permission
        if file.user_id and self.current_user and file.user_id != self.current_user.id:
            raise PermissionDeniedError("You don't have access to this file")
        
        return {
            "file_id": file.file_id,
            "filename": file.original_name,
            "url": file.file_url,
            "thumbnail_url": file.thumbnail_url,
            "size": file.file_size,
            "mime_type": file.mime_type,
            "file_type": file.file_type,
            "session_id": str(file.session_id) if file.session_id else None,
            "user_id": str(file.user_id) if file.user_id else None,
            "uploaded_at": file.created_at.isoformat(),
            "expires_at": file.expires_at.isoformat() if file.expires_at else None
        }
    
    async def delete_file(self, file_id: str) -> bool:
        """
        Delete a file
        
        Args:
            file_id: File ID
        
        Returns:
            True if deleted successfully
        
        Raises:
            NotFoundError: If file not found
            PermissionDeniedError: If user doesn't have permission
        """
        file = self.db.query(File).filter(File.file_id == file_id).first()
        
        if not file:
            raise NotFoundError("File not found")
        
        # Check permission
        if file.user_id and self.current_user and file.user_id != self.current_user.id:
            raise PermissionDeniedError("You don't have permission to delete this file")
        
        # Delete from storage
        await self.storage.delete_file(file.file_path)
        
        # Delete thumbnail if exists
        if file.thumbnail_url:
            thumb_path = file.thumbnail_url.replace("/uploads/", "")
            await self.storage.delete_file(thumb_path)
        
        # Delete from database
        self.db.delete(file)
        self.db.commit()
        
        logger.info(f"File deleted: {file.file_id}")
        return True
    
    async def list_session_files(self, session_id: str, page: int = 1, limit: int = 20) -> Dict:
        """
        List all files in a session
        
        Args:
            session_id: Session ID
            page: Page number
            limit: Items per page
        
        Returns:
            Dictionary with files list and pagination info
        
        Raises:
            PermissionDeniedError: If user doesn't have access
        """
        from app.models.session import Session as ChatSession
        
        query = self.db.query(File).filter(File.session_id == session_id)
        
        # If user is authenticated, also check permission
        if self.current_user:
            session = self.db.query(ChatSession).filter(ChatSession.session_id == session_id).first()
            if session and session.user_id and session.user_id != self.current_user.id:
                raise PermissionDeniedError("You don't have access to this session")
        
        total = query.count()
        files = query.order_by(File.created_at.desc()).offset((page - 1) * limit).limit(limit).all()
        
        return {
            "files": [
                {
                    "file_id": f.file_id,
                    "name": f.original_name,
                    "url": f.file_url,
                    "thumbnail_url": f.thumbnail_url,
                    "size": f.file_size,
                    "type": f.file_type,
                    "uploaded_at": f.created_at.isoformat()
                }
                for f in files
            ],
            "pagination": {
                "page": page,
                "limit": limit,
                "total": total,
                "pages": (total + limit - 1) // limit
            }
        }
    
    async def get_file_path(self, file_id: str) -> Tuple[str, str]:
        """
        Get file path for download
        
        Args:
            file_id: File ID
        
        Returns:
            Tuple of (file_path, original_filename)
        
        Raises:
            NotFoundError: If file not found
            PermissionDeniedError: If user doesn't have access
        """
        file = self.db.query(File).filter(File.file_id == file_id).first()
        
        if not file:
            raise NotFoundError("File not found")
        
        # Check permission
        if file.user_id and self.current_user and file.user_id != self.current_user.id:
            raise PermissionDeniedError("You don't have access to this file")
        
        # Construct full path
        if settings.STORAGE_TYPE == "local":
            full_path = os.path.join(settings.STORAGE_PATH, file.file_path)
            if not os.path.exists(full_path):
                raise NotFoundError("File not found on disk")
        else:
            # For S3, download and return temp file
            content = await self.storage.get_file(file.file_path)
            if not content:
                raise NotFoundError("File content not found")
            
            # Save to temp file
            temp_path = os.path.join("/tmp", f"download_{file_id}_{file.filename}")
            with open(temp_path, "wb") as f:
                f.write(content)
            full_path = temp_path
        
        return full_path, file.original_name
    
    async def _get_file_type(self, file: UploadFile) -> str:
        """
        Determine file type with fallback
        
        Args:
            file: Uploaded file
        
        Returns:
            File type string (image, pdf, document, medical, other)
        """
        file_type = "other"
        
        # Try using python-magic if available
        if MAGIC_AVAILABLE and magic:
            try:
                # Read first few bytes for magic number detection
                content = await file.read(1024)
                await file.seek(0)
                
                mime = magic.from_buffer(content, mime=True)
                
                if mime.startswith('image/'):
                    file_type = "image"
                elif mime == 'application/pdf':
                    file_type = "pdf"
                elif mime.startswith('text/'):
                    file_type = "document"
                elif mime in ['application/dicom', 'application/dicom+json']:
                    file_type = "medical"
                else:
                    file_type = "other"
                    
                logger.debug(f"Magic detected type: {mime} -> {file_type}")
                return file_type
                
            except Exception as e:
                logger.warning(f"Magic detection failed: {e}")
        
        # Fallback to extension-based detection
        return self._get_file_type_from_extension(file.filename)
    
    def _get_file_type_from_extension(self, filename: str) -> str:
        """
        Determine file type from extension
        
        Args:
            filename: Name of the file
        
        Returns:
            File type string
        """
        ext = os.path.splitext(filename)[1].lower()
        
        # Image extensions
        image_extensions = ['.jpg', '.jpeg', '.png', '.gif', '.webp', '.bmp', '.svg', '.ico']
        if ext in image_extensions:
            return "image"
        
        # PDF
        if ext == '.pdf':
            return "pdf"
        
        # Document extensions
        document_extensions = ['.txt', '.rtf', '.doc', '.docx', '.odt', '.md', '.csv', '.xls', '.xlsx']
        if ext in document_extensions:
            return "document"
        
        # Medical imaging extensions
        medical_extensions = ['.dcm', '.nii', '.mhd', '.raw', '.img']
        if ext in medical_extensions:
            return "medical"
        
        # Try mimetypes as last resort
        mime_type, _ = mimetypes.guess_type(filename)
        if mime_type:
            if mime_type.startswith('image/'):
                return "image"
            elif mime_type == 'application/pdf':
                return "pdf"
            elif mime_type.startswith('text/'):
                return "document"
        
        return "other"
    
    async def _generate_thumbnail(self, file_path: str, file_id: str) -> Optional[str]:
        """
        Generate thumbnail for image
        
        Args:
            file_path: Path to the file
            file_id: File ID
        
        Returns:
            Thumbnail URL or None if failed
        """
        try:
            # Only works for local files
            if settings.STORAGE_TYPE != "local":
                return None
            
            full_path = os.path.join(settings.STORAGE_PATH, file_path)
            if not os.path.exists(full_path):
                logger.warning(f"File not found for thumbnail: {full_path}")
                return None
            
            # Open and create thumbnail
            img = Image.open(full_path)
            
            # Convert to RGB if necessary
            if img.mode in ('RGBA', 'LA', 'P'):
                # Create a white background for transparent images
                rgb_img = Image.new('RGB', img.size, (255, 255, 255))
                if img.mode == 'RGBA':
                    rgb_img.paste(img, mask=img.split()[3])  # Use alpha channel as mask
                else:
                    rgb_img.paste(img)
                img = rgb_img
            
            img.thumbnail((200, 200))
            
            # Save thumbnail
            thumb_filename = f"thumb_{os.path.basename(file_path)}"
            thumb_dir = os.path.dirname(full_path)
            
            # Change extension to jpg for thumbnails
            base_name = os.path.splitext(thumb_filename)[0]
            thumb_path = os.path.join(thumb_dir, base_name + '.jpg')
            
            img.save(thumb_path, "JPEG", quality=85, optimize=True)
            
            # Return URL
            thumb_rel_path = os.path.join(os.path.dirname(file_path), base_name + '.jpg')
            logger.info(f"Thumbnail generated: {thumb_rel_path}")
            return f"/uploads/{thumb_rel_path}"
            
        except Exception as e:
            logger.error(f"Failed to generate thumbnail: {e}")
            return None
    
    async def save_uploaded_file(
        self,
        file: UploadFile,
        user_id: Optional[str] = None,
        session_id: Optional[str] = None,
        is_temp: bool = False
    ) -> Tuple[str, str, int]:
        """
        Save uploaded file (wrapper for storage service)
        
        Args:
            file: Uploaded file
            user_id: User ID
            session_id: Session ID
            is_temp: Whether file is temporary
        
        Returns:
            Tuple of (file_path, file_url, file_size)
        """
        return await self.storage.save_file(file, user_id, session_id, is_temp)