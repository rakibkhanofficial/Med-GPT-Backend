from sqlalchemy import Column, String, Text, Boolean, DateTime, JSON, Integer, ForeignKey
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import relationship
import uuid
from datetime import datetime

from app.core.database import Base

class Message(Base):
    __tablename__ = "messages"
    
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    message_id = Column(String, unique=True, index=True)
    
    # Foreign Keys
    session_id = Column(UUID(as_uuid=True), ForeignKey("sessions.id"), nullable=False)
    user_id = Column(UUID(as_uuid=True), ForeignKey("users.id"), nullable=True)
    
    # Message content
    role = Column(String)  # user, assistant, system
    content = Column(Text)
    task_type = Column(String, nullable=True)  # general, imaging, report, etc.
    
    # Files
    files = Column(JSON, default=[])  # List of file IDs/URLs
    
    # Metadata
    tokens = Column(Integer, nullable=True)
    processing_time = Column(Integer, nullable=True)  # in seconds
    sources = Column(JSON, nullable=True)  # For citations/sources
    
    # Status
    status = Column(String, default="delivered")  # delivered, read, edited, deleted
    is_edited = Column(Boolean, default=False)
    
    # Timestamps
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    read_at = Column(DateTime, nullable=True)
    
    # Relationships
    session = relationship("Session", back_populates="messages")
    user = relationship("User")
    
    def __repr__(self):
        return f"<Message {self.message_id}>"