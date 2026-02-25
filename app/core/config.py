import os
from typing import List, Optional
from pydantic_settings import BaseSettings
from pydantic import AnyHttpUrl, validator
from dotenv import load_dotenv

load_dotenv()

class Settings(BaseSettings):
    # API
    API_V1_STR: str = "/api/v1"
    PROJECT_NAME: str = "MedGPT"
    VERSION: str = "1.0.0"
    DESCRIPTION: str = "Medical AI Assistant SaaS Platform"
    
    # Environment
    ENVIRONMENT: str = os.getenv("ENVIRONMENT", "development")
    DEBUG: bool = ENVIRONMENT == "development"
    
    # Server
    HOST: str = os.getenv("HOST", "0.0.0.0")
    PORT: int = int(os.getenv("PORT", "7000"))
    
    # CORS
    BACKEND_CORS_ORIGINS: List[AnyHttpUrl] = []
    
    @validator("BACKEND_CORS_ORIGINS", pre=True)
    def assemble_cors_origins(cls, v: str | List[str]) -> List[str] | str:
        if isinstance(v, str) and not v.startswith("["):
            return [i.strip() for i in v.split(",")]
        elif isinstance(v, (list, str)):
            return v
        raise ValueError(v)
    
    # Database
    POSTGRES_SERVER: str = os.getenv("POSTGRES_SERVER", "localhost")
    POSTGRES_USER: str = os.getenv("POSTGRES_USER", "medgpt")
    POSTGRES_PASSWORD: str = os.getenv("POSTGRES_PASSWORD", "medgpt123")
    POSTGRES_DB: str = os.getenv("POSTGRES_DB", "medgpt")
    DATABASE_URL: Optional[str] = None
    
    @property
    def SQLALCHEMY_DATABASE_URI(self) -> str:
        if self.DATABASE_URL:
            return self.DATABASE_URL
        return f"postgresql://{self.POSTGRES_USER}:{self.POSTGRES_PASSWORD}@{self.POSTGRES_SERVER}/{self.POSTGRES_DB}"
    
    # Redis
    REDIS_HOST: str = os.getenv("REDIS_HOST", "localhost")
    REDIS_PORT: int = int(os.getenv("REDIS_PORT", "6379"))
    REDIS_URL: str = f"redis://{REDIS_HOST}:{REDIS_PORT}"
    
    # JWT
    SECRET_KEY: str = os.getenv("SECRET_KEY", "your-secret-key-here-change-in-production")
    REFRESH_SECRET_KEY: str = os.getenv("REFRESH_SECRET_KEY", "your-refresh-secret-key-here")
    ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = int(os.getenv("ACCESS_TOKEN_EXPIRE_MINUTES", "60"))
    REFRESH_TOKEN_EXPIRE_DAYS: int = int(os.getenv("REFRESH_TOKEN_EXPIRE_DAYS", "30"))
    
    # Google OAuth
    GOOGLE_CLIENT_ID: Optional[str] = os.getenv("GOOGLE_CLIENT_ID")
    GOOGLE_CLIENT_SECRET: Optional[str] = os.getenv("GOOGLE_CLIENT_SECRET")
    
    # Apple OAuth
    APPLE_CLIENT_ID: Optional[str] = os.getenv("APPLE_CLIENT_ID")
    APPLE_TEAM_ID: Optional[str] = os.getenv("APPLE_TEAM_ID")
    APPLE_KEY_ID: Optional[str] = os.getenv("APPLE_KEY_ID")
    APPLE_PRIVATE_KEY: Optional[str] = os.getenv("APPLE_PRIVATE_KEY")
    
    # Gemini AI
    GEMINI_API_KEY: str = os.getenv("GEMINI_API_KEY", "")
    GEMINI_MODEL: str = os.getenv("GEMINI_MODEL", "gemini-1.5-flash")
    GEMINI_VISION_MODEL: str = os.getenv("GEMINI_VISION_MODEL", "gemini-1.5-pro-vision")
    
    # OpenAI (for embeddings)
    OPENAI_API_KEY: Optional[str] = os.getenv("OPENAI_API_KEY")
    
    # Storage (RustFS/S3 compatible)
    STORAGE_TYPE: str = os.getenv("STORAGE_TYPE", "local")  # local, s3, minio, rustfs
    STORAGE_PATH: str = os.getenv("STORAGE_PATH", "uploads")
    STORAGE_BUCKET: str = os.getenv("STORAGE_BUCKET", "medgpt")
    
    # S3 / MinIO / RustFS
    S3_ENDPOINT: Optional[str] = os.getenv("S3_ENDPOINT")
    S3_ACCESS_KEY: Optional[str] = os.getenv("S3_ACCESS_KEY")
    S3_SECRET_KEY: Optional[str] = os.getenv("S3_SECRET_KEY")
    S3_REGION: Optional[str] = os.getenv("S3_REGION", "us-east-1")
    S3_PUBLIC_URL: Optional[str] = os.getenv("S3_PUBLIC_URL")
    
    # Rate Limiting
    RATE_LIMIT_ENABLED: bool = True
    RATE_LIMIT_GUEST: int = int(os.getenv("RATE_LIMIT_GUEST", "10"))  # requests per minute
    RATE_LIMIT_FREE: int = int(os.getenv("RATE_LIMIT_FREE", "30"))
    RATE_LIMIT_PRO: int = int(os.getenv("RATE_LIMIT_PRO", "100"))
    RATE_LIMIT_ENTERPRISE: int = int(os.getenv("RATE_LIMIT_ENTERPRISE", "500"))
    
    # File Upload
    MAX_FILE_SIZE_GUEST: int = 5 * 1024 * 1024  # 5MB
    MAX_FILE_SIZE_FREE: int = 10 * 1024 * 1024  # 10MB
    MAX_FILE_SIZE_PRO: int = 50 * 1024 * 1024   # 50MB
    MAX_FILE_SIZE_ENTERPRISE: int = 200 * 1024 * 1024  # 200MB
    
    ALLOWED_EXTENSIONS: List[str] = [
        ".jpg", ".jpeg", ".png", ".gif", ".webp", ".bmp",
        ".pdf", ".txt", ".rtf", ".dcm", ".nii"
    ]
    
    # Email
    SMTP_HOST: Optional[str] = os.getenv("SMTP_HOST")
    SMTP_PORT: int = int(os.getenv("SMTP_PORT", "587"))
    SMTP_USER: Optional[str] = os.getenv("SMTP_USER")
    SMTP_PASSWORD: Optional[str] = os.getenv("SMTP_PASSWORD")
    SMTP_FROM: Optional[str] = os.getenv("SMTP_FROM", "noreply@medgpt.com")
    
    # Frontend URLs
    FRONTEND_URL: str = os.getenv("FRONTEND_URL", "http://localhost:3000")
    
    # RAG Database
    MEDICINE_JSON_PATH: str = os.getenv("MEDICINE_JSON_PATH", "./rag_database/Full_Med_Dataset.json")
    MEDICINE_CSV_PATH: str = os.getenv("MEDICINE_CSV_PATH", "./rag_database/all_medicine_database.csv")
    
    class Config:
        case_sensitive = True
        env_file = ".env"

settings = Settings()