from fastapi import APIRouter, Depends, HTTPException, UploadFile, File, Form, Request
from fastapi.responses import StreamingResponse
from sqlalchemy.orm import Session
from typing import List, Optional
import json
import asyncio

from app.core.database import get_db, get_redis
from app.core.security import get_current_user, get_current_active_user
from app.models.user import User
from app.schemas.chat import ChatMessage, FeedbackRequest, ChatHistoryResponse
from app.services.chat_service import ChatService
from app.services.medical_service import MedicalService
from app.utils.sse import SSEEncoder
from app.core.exceptions import NotFoundError, SubscriptionRequiredError
from app.utils.rate_limit import check_rate_limit

router = APIRouter(prefix="/chat", tags=["Chat"])

@router.post("/message")
async def send_message(
    request: Request,
    session_id: str = Form(...),
    message: str = Form(...),
    task_type: str = Form("general"),
    files: List[UploadFile] = File(None),
    current_user: Optional[User] = Depends(get_current_user),
    db: Session = Depends(get_db),
    redis_client = Depends(get_redis)
):
    """Send a message with Server-Sent Events streaming response"""
    
    # Check rate limit
    client_id = current_user.id if current_user else request.client.host
    await check_rate_limit(client_id, current_user, redis_client)
    
    # Check subscription limits
    if current_user:
        await check_subscription_limits(current_user, task_type, files)
    
    chat_service = ChatService(db, redis_client, current_user)
    medical_service = MedicalService(db, redis_client, current_user)
    
    async def event_generator():
        try:
            # Process message based on task type
            if task_type in ["imaging", "report", "prescription"]:
                processor = medical_service.process_medical_task
            elif task_type == "drug_info":
                processor = chat_service.process_drug_info
            elif task_type == "case_study":
                processor = medical_service.process_case_study
            else:
                processor = chat_service.process_general_chat
            
            async for event in processor(session_id, message, task_type, files):
                yield f"event: {event['type']}\ndata: {json.dumps(event, cls=SSEEncoder)}\n\n"
                
        except Exception as e:
            error_event = {
                "type": "error",
                "code": getattr(e, "error_code", "INTERNAL_ERROR"),
                "message": str(e)
            }
            yield f"event: error\ndata: {json.dumps(error_event)}\n\n"
    
    return StreamingResponse(
        event_generator(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no"
        }
    )

@router.get("/history/{session_id}", response_model=ChatHistoryResponse)
async def get_chat_history(
    session_id: str,
    page: int = 1,
    limit: int = 50,
    before: Optional[str] = None,
    current_user: Optional[User] = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Get chat history for a session with pagination"""
    chat_service = ChatService(db, current_user=current_user)
    history = await chat_service.get_history(session_id, page, limit, before)
    return ChatHistoryResponse(data=history)

@router.delete("/message/{message_id}")
async def delete_message(
    message_id: str,
    current_user: Optional[User] = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Delete a message"""
    chat_service = ChatService(db, current_user=current_user)
    await chat_service.delete_message(message_id)
    return {"success": True, "message": "Message deleted successfully"}

@router.put("/message/{message_id}")
async def edit_message(
    message_id: str,
    content: str,
    current_user: Optional[User] = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Edit a message"""
    chat_service = ChatService(db, current_user=current_user)
    result = await chat_service.edit_message(message_id, content)
    return {"success": True, "data": result}

@router.post("/feedback")
async def submit_feedback(
    feedback: FeedbackRequest,
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db)
):
    """Submit feedback on a response"""
    chat_service = ChatService(db, current_user=current_user)
    await chat_service.submit_feedback(feedback)
    return {"success": True, "message": "Feedback submitted successfully"}

async def check_subscription_limits(user: User, task_type: str, files: Optional[List]):
    """Check if user's subscription allows this operation"""
    # Implement subscription limit checking logic
    pass