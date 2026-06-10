from fastapi import APIRouter, Depends, HTTPException
from bson import ObjectId
from bson.errors import InvalidId

from services.conversation_service import (
    create_conversation,
    get_messages,
    get_conversation,
    list_conversations,
)
from dependencies.auth import get_current_user
from database.mongodb import db

router = APIRouter()


# ─── Create Conversation (kept for backwards compatibility) ───────────────────

@router.post("/conversations")
def create_new_conversation(current_user=Depends(get_current_user)):
    """
    Explicitly create a new conversation.

    Note: Calling this endpoint manually is no longer required.
    Sending a message via POST /chat without a conversation_id
    automatically creates a conversation and returns its ID.
    This endpoint is kept for backwards compatibility.
    """
    conversation_id = create_conversation(str(current_user["_id"]))
    return {"conversation_id": conversation_id}


# ─── List Conversations ───────────────────────────────────────────────────────

@router.get("/conversations")
def list_user_conversations(current_user=Depends(get_current_user)):
    """
    Return all conversations for the authenticated user (most recent first).
    Used by the frontend sidebar to render the conversation list.

    Response:
        [
          {
            "conversation_id": "...",
            "title": "Book a meeting",
            "created_at": "...",
            "updated_at": "..."
          },
          ...
        ]
    """
    return list_conversations(str(current_user["_id"]))


# ─── Get Single Conversation Metadata ────────────────────────────────────────

@router.get("/conversations/{conversation_id}")
def get_conversation_metadata(
    conversation_id: str,
    current_user=Depends(get_current_user),
):
    """
    Return metadata for a single conversation (title, timestamps).
    Does not include messages — use /conversations/{id}/messages for that.
    """
    try:
        conversation = db.conversations.find_one(
            {"_id": ObjectId(conversation_id), "user_id": str(current_user["_id"])}
        )
    except InvalidId:
        raise HTTPException(status_code=400, detail="Invalid conversation ID")

    if not conversation:
        raise HTTPException(status_code=404, detail="Conversation not found")

    return {
        "conversation_id": str(conversation["_id"]),
        "title": conversation.get("title") or "New Chat",
        "booking_active": conversation.get("booking_active", False),
        "created_at": conversation.get("created_at"),
        "updated_at": conversation.get("updated_at"),
    }


# ─── Get Messages ─────────────────────────────────────────────────────────────

@router.get("/conversations/{conversation_id}/messages")
def get_conversation_messages(
    conversation_id: str,
    current_user=Depends(get_current_user),
):
    """Return all messages in a conversation (user + assistant turns)."""
    return get_messages(conversation_id, str(current_user["_id"]))


# ─── Delete Conversation ──────────────────────────────────────────────────────

@router.delete("/conversations/{conversation_id}")
def delete_conversation(
    conversation_id: str,
    current_user=Depends(get_current_user),
):
    """
    Delete a conversation and all its messages.
    Only the owning user can delete their own conversations.
    """
    try:
        result = db.conversations.delete_one(
            {"_id": ObjectId(conversation_id), "user_id": str(current_user["_id"])}
        )
    except InvalidId:
        raise HTTPException(status_code=400, detail="Invalid conversation ID")

    if result.deleted_count == 0:
        raise HTTPException(
            status_code=404,
            detail="Conversation not found or you do not have permission to delete it",
        )

    # Delete all associated messages
    db.messages.delete_many({"conversation_id": conversation_id})

    return {"message": "Conversation deleted successfully"}