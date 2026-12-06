from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session
from app.database import get_db
from app.schemas import ChatRequest, ChatResponse
from app.ml.chatbot_agent import run_transit_assistant

router = APIRouter(prefix="/api/chat", tags=["Chatbot"])

@router.post("/", response_model=ChatResponse)
def chat_endpoint(payload: ChatRequest, db: Session = Depends(get_db)):
    result = run_transit_assistant(user_message=payload.message, session_id=payload.session_id, db=db)
    return ChatResponse(reply=result["reply"], matched_items=result.get("matched_items", []))
