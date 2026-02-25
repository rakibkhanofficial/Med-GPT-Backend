"""
Server-Sent Events (SSE) utilities
"""
import json
from datetime import datetime, date
from typing import Any, Dict, Optional
from uuid import UUID

class SSEEncoder(json.JSONEncoder):
    """Custom JSON encoder for SSE events"""
    
    def default(self, obj: Any) -> Any:
        if isinstance(obj, datetime):
            return obj.isoformat()
        if isinstance(obj, date):
            return obj.isoformat()
        if isinstance(obj, UUID):
            return str(obj)
        if hasattr(obj, 'dict'):
            return obj.dict()
        return super().default(obj)

def create_sse_event(
    event_type: str,
    data: Dict[str, Any],
    event_name: Optional[str] = None
) -> str:
    """
    Create a formatted SSE event
    
    Args:
        event_type: Type of event (message, status, error, etc.)
        data: Event data
        event_name: Optional custom event name
    
    Returns:
        Formatted SSE event string
    """
    event_data = {
        "type": event_type,
        **data,
        "timestamp": datetime.utcnow().isoformat()
    }
    
    json_data = json.dumps(event_data, cls=SSEEncoder)
    
    if event_name:
        return f"event: {event_name}\ndata: {json_data}\n\n"
    return f"event: message\ndata: {json_data}\n\n"

class SSEEvent:
    """SSE event builder class"""
    
    @staticmethod
    def start(message_id: str, files: list = None) -> str:
        return create_sse_event("start", {
            "message_id": message_id,
            "files": files or []
        })
    
    @staticmethod
    def chunk(content: str, message_id: str, done: bool = False) -> str:
        return create_sse_event("chunk", {
            "content": content,
            "message_id": message_id,
            "done": done
        })
    
    @staticmethod
    def complete(
        message_id: str,
        content: str,
        tokens: int = 0,
        processing_time: float = 0
    ) -> str:
        return create_sse_event("complete", {
            "message_id": message_id,
            "content": content,
            "tokens": tokens,
            "processing_time": processing_time,
            "saved": True
        })
    
    @staticmethod
    def status(stage: str, progress: int, message: str = "") -> str:
        return create_sse_event("status", {
            "stage": stage,
            "progress": progress,
            "message": message
        })
    
    @staticmethod
    def source(source_type: str, data: Dict[str, Any]) -> str:
        return create_sse_event("source", {
            "source": source_type,
            **data
        })
    
    @staticmethod
    def error(code: str, message: str, details: Dict = None) -> str:
        return create_sse_event("error", {
            "code": code,
            "message": message,
            "details": details or {}
        }, event_name="error")
    
    @staticmethod
    def ping() -> str:
        return "event: ping\ndata: {}\n\n"