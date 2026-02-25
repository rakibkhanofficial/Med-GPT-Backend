from fastapi import APIRouter, Depends, UploadFile, File, Form, HTTPException
from sqlalchemy.orm import Session
from typing import List, Optional
from datetime import datetime

from app.core.database import get_db, get_redis
from app.core.security import get_current_user, get_current_active_user
from app.models.user import User
from app.services.medical_service import MedicalService
from app.services.rag_service import RAGService
from app.utils.rate_limit import check_rate_limit
from app.schemas.chat import ChatHistoryResponse

router = APIRouter(prefix="/medical", tags=["Medical"])

@router.post("/imaging")
async def medical_imaging(
    session_id: str = Form(...),
    message: str = Form(...),
    files: List[UploadFile] = File(None),
    image_type: str = Form("xray"),
    current_user: Optional[User] = Depends(get_current_user),
    db: Session = Depends(get_db),
    redis_client = Depends(get_redis)
):
    """Analyze medical images (X-rays, CT scans, MRIs, etc.)"""
    medical_service = MedicalService(db, redis_client, current_user)
    
    async def event_generator():
        async for event in medical_service.analyze_medical_images(
            session_id, message, files, image_type
        ):
            yield f"event: {event['type']}\ndata: {json.dumps(event)}\n\n"
    
    return StreamingResponse(event_generator(), media_type="text/event-stream")

@router.post("/report")
async def analyze_report(
    session_id: str = Form(...),
    message: str = Form(...),
    files: List[UploadFile] = File(None),
    report_type: str = Form("general"),
    current_user: Optional[User] = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Analyze medical reports (PDFs, lab results)"""
    medical_service = MedicalService(db, current_user=current_user)
    
    async def event_generator():
        async for event in medical_service.analyze_medical_report(
            session_id, message, files, report_type
        ):
            yield f"event: {event['type']}\ndata: {json.dumps(event)}\n\n"
    
    return StreamingResponse(event_generator(), media_type="text/event-stream")

@router.post("/prescription")
async def analyze_prescription(
    session_id: str = Form(...),
    message: str = Form(...),
    files: List[UploadFile] = File(None),
    current_user: Optional[User] = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Analyze prescription images"""
    medical_service = MedicalService(db, current_user=current_user)
    
    async def event_generator():
        async for event in medical_service.analyze_prescription(
            session_id, message, files
        ):
            yield f"event: {event['type']}\ndata: {json.dumps(event)}\n\n"
    
    return StreamingResponse(event_generator(), media_type="text/event-stream")

@router.post("/drug-info")
async def drug_information(
    session_id: str = Form(...),
    message: str = Form(...),
    use_web_search: bool = Form(True),
    current_user: Optional[User] = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Get drug information using RAG with web search fallback"""
    rag_service = RAGService(db)
    
    async def event_generator():
        async for event in rag_service.get_drug_info(
            session_id, message, use_web_search
        ):
            yield f"event: {event['type']}\ndata: {json.dumps(event)}\n\n"
    
    return StreamingResponse(event_generator(), media_type="text/event-stream")

@router.post("/doctor-finder")
async def find_doctors(
    session_id: str = Form(...),
    message: str = Form(...),
    location: Optional[str] = Form(None),
    specialty: Optional[str] = Form(None),
    current_user: Optional[User] = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Find doctors and hospitals based on location and specialty"""
    medical_service = MedicalService(db, current_user=current_user)
    
    async def event_generator():
        async for event in medical_service.find_doctors(
            session_id, message, location, specialty
        ):
            yield f"event: {event['type']}\ndata: {json.dumps(event)}\n\n"
    
    return StreamingResponse(event_generator(), media_type="text/event-stream")

@router.post("/case-study")
async def analyze_case_study(
    session_id: str = Form(...),
    message: str = Form(...),
    files: List[UploadFile] = File(None),
    current_user: Optional[User] = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Analyze medical case studies with multiple files"""
    medical_service = MedicalService(db, current_user=current_user)
    
    async def event_generator():
        async for event in medical_service.analyze_case_study(
            session_id, message, files
        ):
            yield f"event: {event['type']}\ndata: {json.dumps(event)}\n\n"
    
    return StreamingResponse(event_generator(), media_type="text/event-stream")