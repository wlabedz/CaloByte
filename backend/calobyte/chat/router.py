from fastapi import APIRouter, HTTPException

from calobyte.chat.schemas import ChatRequest, ChatResponse
from calobyte.chat.service import run_chat
from calobyte.core.db import DbSession
from calobyte.core.gemini import AIServiceError
from calobyte.users.auth import CurrentUser

router = APIRouter(tags=["chat"])


@router.post("/chat", response_model=ChatResponse)
def chat(data: ChatRequest, db: DbSession, user: CurrentUser):
    try:
        return run_chat(db, data.message, data.interaction_id)._asdict()
    except AIServiceError:
        # Includes free-tier rate limits (429) and expired conversations.
        raise HTTPException(502, "Usługa AI jest chwilowo niedostępna.") from None
