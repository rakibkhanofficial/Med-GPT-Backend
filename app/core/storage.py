import os
import uuid
import shutil
import aiofiles
from pathlib import Path
from typing import BinaryIO, Optional, Tuple
from datetime import datetime, timedelta
import boto3
from botocore.exceptions import ClientError
from fastapi import UploadFile, HTTPException
import mimetypes

from app.core.config import settings

class StorageService:
    def __init__(self):
        self.storage_type = settings.STORAGE_TYPE
        self.base_path = Path(settings.STORAGE_PATH)
        self.base_path.mkdir(exist_ok=True)
        
        if self.storage_type in ["s3", "minio", "rustfs"]:
            self._init_s3_client()
    
    def _init_s3_client(self):
        """Initialize S3 compatible client (works with RustFS, MinIO, AWS S3)"""
        self.s3_client = boto3.client(
            's3',
            endpoint_url=settings.S3_ENDPOINT,
            aws_access_key_id=settings.S3_ACCESS_KEY,
            aws_secret_access_key=settings.S3_SECRET_KEY,
            region_name=settings.S3_REGION
        )
        self.bucket = settings.STORAGE_BUCKET
        
        # Create bucket if it doesn't exist
        try:
            self.s3_client.head_bucket(Bucket=self.bucket)
        except ClientError:
            self.s3_client.create_bucket(Bucket=self.bucket)
    
    async def save_file(
        self,
        file: UploadFile,
        user_id: Optional[str] = None,
        session_id: Optional[str] = None,
        is_temp: bool = False
    ) -> Tuple[str, str, int]:
        """
        Save file to storage
        Returns: (file_path, file_url, file_size)
        """
        # Generate unique filename
        original_name = file.filename
        ext = os.path.splitext(original_name)[1].lower()
        file_id = str(uuid.uuid4())
        filename = f"{file_id}{ext}"
        
        # Determine path structure
        if is_temp:
            relative_path = f"temp/{filename}"
        elif user_id and session_id:
            relative_path = f"users/{user_id}/sessions/{session_id}/{filename}"
        elif session_id:
            relative_path = f"sessions/{session_id}/{filename}"
        else:
            relative_path = f"uploads/{filename}"
        
        # Read file content
        content = await file.read()
        file_size = len(content)
        
        if self.storage_type == "local":
            # Local filesystem
            full_path = self.base_path / relative_path
            full_path.parent.mkdir(parents=True, exist_ok=True)
            
            async with aiofiles.open(full_path, 'wb') as f:
                await f.write(content)
            
            file_url = f"/uploads/{relative_path}"
            
        else:
            # S3/RustFS/MinIO
            try:
                self.s3_client.put_object(
                    Bucket=self.bucket,
                    Key=relative_path,
                    Body=content,
                    ContentType=file.content_type or mimetypes.guess_type(filename)[0]
                )
                
                # Generate URL
                if settings.S3_PUBLIC_URL:
                    file_url = f"{settings.S3_PUBLIC_URL}/{relative_path}"
                else:
                    file_url = f"/uploads/{relative_path}"
                    
            except ClientError as e:
                raise HTTPException(status_code=500, detail=f"Storage error: {str(e)}")
        
        return relative_path, file_url, file_size
    
    async def delete_file(self, file_path: str) -> bool:
        """Delete file from storage"""
        try:
            if self.storage_type == "local":
                full_path = self.base_path / file_path
                if full_path.exists():
                    full_path.unlink()
                    return True
            else:
                self.s3_client.delete_object(Bucket=self.bucket, Key=file_path)
                return True
        except Exception as e:
            print(f"Error deleting file: {e}")
            return False
    
    async def get_file(self, file_path: str) -> Optional[bytes]:
        """Get file content"""
        try:
            if self.storage_type == "local":
                full_path = self.base_path / file_path
                if full_path.exists():
                    async with aiofiles.open(full_path, 'rb') as f:
                        return await f.read()
            else:
                response = self.s3_client.get_object(Bucket=self.bucket, Key=file_path)
                return response['Body'].read()
        except Exception as e:
            print(f"Error getting file: {e}")
            return None
    
    async def cleanup_temp_files(self, hours: int = 24):
        """Clean up temporary files older than specified hours"""
        if self.storage_type == "local":
            temp_path = self.base_path / "temp"
            if temp_path.exists():
                cutoff = datetime.now() - timedelta(hours=hours)
                for file_path in temp_path.glob("*"):
                    if file_path.is_file():
                        mtime = datetime.fromtimestamp(file_path.stat().st_mtime)
                        if mtime < cutoff:
                            file_path.unlink()
        else:
            # List objects in temp folder
            response = self.s3_client.list_objects_v2(
                Bucket=self.bucket,
                Prefix="temp/"
            )
            
            if 'Contents' in response:
                cutoff = datetime.now() - timedelta(hours=hours)
                for obj in response['Contents']:
                    if obj['LastModified'].replace(tzinfo=None) < cutoff:
                        self.s3_client.delete_object(
                            Bucket=self.bucket,
                            Key=obj['Key']
                        )

storage_service = StorageService()