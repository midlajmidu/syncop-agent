from typing import Optional
from fastapi import APIRouter, Depends
from pydantic import BaseModel

from services.chat_service import chat
from dependencies.auth import get_current_user
from dependencies.rate_limit import check_chat_rate_limit

router = APIRouter()


class ChatRequest(BaseModel):
    message: str
    # conversation_id is OPTIONAL — when omitted the backend auto-creates a
    # new conversation and returns its ID in the response (ChatGPT-style UX).
    conversation_id: Optional[str] = None


@router.post("/chat", dependencies=[Depends(check_chat_rate_limit)])
def chat_endpoint(
    request: ChatRequest,
    current_user=Depends(get_current_user),
):
    """
    Send a message to the AI assistant.

    - If conversation_id is provided, the message is added to that conversation.
    - If conversation_id is omitted (or null), a new conversation is automatically
      created. The generated conversation_id is returned in the response so the
      frontend can track the thread from that point onwards.

    Response:
        {
          "answer": "<assistant reply>",
          "conversation_id": "<uuid>"
        }
    """
    return chat(
        request.conversation_id,
        request.message,
        str(current_user["_id"]),
    )