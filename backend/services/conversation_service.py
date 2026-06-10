"""
Conversation and booking state persistence.
"""
import hashlib
from datetime import datetime, timezone

from bson import ObjectId
from bson.errors import InvalidId

from database.mongodb import db

DEFAULT_EMAIL_DATA = {
    "to": [],
    "cc": [],
    "bcc": [],
    "subject": "",
    "body": "",
    "topic": "",
    "knowledge_request": "",
    "email_type": "",
    "rag_context": "",
    "rag_sources": [],
    "awaiting_confirmation": False,
}

DEFAULT_BOOKING_DATA = {
    "event_type": None,
    "event_type_uri": None,
    "date": None,
    "available_slots": [],
    "raw_slots": [],
    "slots_date": None,
    "time": None,
    "raw_time": None,
    "name": None,
    "email": None,
}


def _utcnow():
    return datetime.now(timezone.utc)


def _conversation_query(conversation_id: str, user_id: str | None = None) -> dict:
    query = {"_id": ObjectId(conversation_id)}
    if user_id is not None:
        query["user_id"] = user_id
    return query


def create_conversation(user_id: str) -> str:
    doc = {
        "user_id": user_id,
        "title": None,
        "booking_active": False,
        "booking_step": None,
        "booking_data": {},
        "email_active": False,
        "email_step": None,
        "email_data": {},
        "suspended_booking": None,
        "pending_resume_prompt": False,
        "pending_question": None,
        "last_response_hash": None,
        "last_booking_prompt": None,
        "last_pending_question": None,
        "last_processed_message_id": None,
        "conversation_state": {},
        "last_rag_context": None,
        "last_rag_answer": None,
        "last_assistant_response": None,
        "created_at": _utcnow(),
        "updated_at": _utcnow(),
    }
    result = db.conversations.insert_one(doc)
    return str(result.inserted_id)


def get_or_create_conversation(conversation_id: str | None, user_id: str) -> str:
    if not conversation_id or not str(conversation_id).strip():
        return create_conversation(user_id)

    try:
        conv = db.conversations.find_one(_conversation_query(conversation_id, user_id))
    except InvalidId:
        return create_conversation(user_id)

    if conv:
        return str(conv["_id"])

    return create_conversation(user_id)


def get_conversation(conversation_id: str) -> dict | None:
    try:
        conv = db.conversations.find_one({"_id": ObjectId(conversation_id)})
    except InvalidId:
        return None
    if not conv:
        return None
    conv["conversation_id"] = str(conv["_id"])
    return conv


def list_conversations(user_id: str) -> list[dict]:
    conversations = db.conversations.find({"user_id": user_id}).sort("updated_at", -1)
    return [
        {
            "conversation_id": str(conv["_id"]),
            "title": conv.get("title") or "New Chat",
            "created_at": conv.get("created_at"),
            "updated_at": conv.get("updated_at"),
        }
        for conv in conversations
    ]


def set_conversation_title(conversation_id: str, title: str) -> None:
    db.conversations.update_one(
        {"_id": ObjectId(conversation_id)},
        {"$set": {"title": title[:120], "updated_at": _utcnow()}},
    )


def save_message(conversation_id: str, role: str, content: str) -> str:
    message = {
        "conversation_id": conversation_id,
        "role": role,
        "content": content,
        "created_at": _utcnow(),
    }
    result = db.messages.insert_one(message)
    db.conversations.update_one(
        {"_id": ObjectId(conversation_id)},
        {"$set": {"updated_at": _utcnow()}},
    )
    return str(result.inserted_id)


def get_conversation_history(conversation_id: str, limit: int = 10) -> list[dict]:
    messages = (
        db.messages.find({"conversation_id": conversation_id})
        .sort("created_at", -1)
        .limit(limit)
    )
    history = [{"role": msg["role"], "content": msg["content"]} for msg in messages]
    history.reverse()
    return history


def get_messages(conversation_id: str, user_id: str) -> list[dict]:
    conv = db.conversations.find_one(_conversation_query(conversation_id, user_id))
    if not conv:
        return []

    messages = db.messages.find({"conversation_id": conversation_id}).sort("created_at", 1)
    return [
        {
            "role": msg["role"],
            "content": msg["content"],
            "created_at": msg.get("created_at"),
        }
        for msg in messages
    ]


def update_booking_state(
    conversation_id: str,
    active: bool,
    step: str | None,
    booking_data: dict,
) -> None:
    db.conversations.update_one(
        {"_id": ObjectId(conversation_id)},
        {
            "$set": {
                "booking_active": active,
                "booking_step": step,
                "booking_data": booking_data,
                "updated_at": _utcnow(),
            }
        },
    )


def update_booking_data(conversation_id: str, booking_data: dict) -> None:
    db.conversations.update_one(
        {"_id": ObjectId(conversation_id)},
        {"$set": {"booking_data": booking_data, "updated_at": _utcnow()}},
    )


def update_booking_step(conversation_id: str, step: str) -> None:
    db.conversations.update_one(
        {"_id": ObjectId(conversation_id)},
        {"$set": {"booking_step": step, "updated_at": _utcnow()}},
    )


def update_email_state(
    conversation_id: str,
    active: bool,
    step: str | None,
    email_data: dict,
) -> None:
    db.conversations.update_one(
        {"_id": ObjectId(conversation_id)},
        {
            "$set": {
                "email_active": active,
                "email_step": step,
                "email_data": email_data,
                "updated_at": _utcnow(),
            }
        },
    )


def update_email_data(conversation_id: str, email_data: dict) -> None:
    db.conversations.update_one(
        {"_id": ObjectId(conversation_id)},
        {"$set": {"email_data": email_data, "updated_at": _utcnow()}},
    )


def update_email_step(conversation_id: str, step: str) -> None:
    db.conversations.update_one(
        {"_id": ObjectId(conversation_id)},
        {"$set": {"email_step": step, "updated_at": _utcnow()}},
    )


def reset_email_state(conversation_id: str) -> None:
    db.conversations.update_one(
        {"_id": ObjectId(conversation_id)},
        {
            "$set": {
                "email_active": False,
                "email_step": None,
                "email_data": {},
                "updated_at": _utcnow(),
            }
        },
    )


def reset_booking_state(conversation_id: str) -> None:
    db.conversations.update_one(
        {"_id": ObjectId(conversation_id)},
        {
            "$set": {
                "booking_active": False,
                "booking_step": None,
                "booking_data": {},
                "pending_resume_prompt": False,
                "pending_question": None,
                "updated_at": _utcnow(),
            }
        },
    )


def suspend_booking_state(
    conversation_id: str,
    booking_step: str | None,
    booking_data: dict,
) -> None:
    db.conversations.update_one(
        {"_id": ObjectId(conversation_id)},
        {
            "$set": {
                "booking_active": False,
                "suspended_booking": {
                    "booking_step": booking_step,
                    "booking_data": booking_data,
                },
                "updated_at": _utcnow(),
            }
        },
    )


def resume_booking_state(conversation_id: str) -> bool:
    conv = get_conversation(conversation_id)
    if not conv or not conv.get("suspended_booking"):
        return False

    suspended = conv["suspended_booking"]
    db.conversations.update_one(
        {"_id": ObjectId(conversation_id)},
        {
            "$set": {
                "booking_active": True,
                "booking_step": suspended.get("booking_step"),
                "booking_data": suspended.get("booking_data", {}),
                "suspended_booking": None,
                "pending_resume_prompt": False,
                "pending_question": None,
                "updated_at": _utcnow(),
            }
        },
    )
    return True


def set_pending_resume_prompt(conversation_id: str, value: bool) -> None:
    db.conversations.update_one(
        {"_id": ObjectId(conversation_id)},
        {"$set": {"pending_resume_prompt": value, "updated_at": _utcnow()}},
    )


def set_pending_question(conversation_id: str, pending_question: dict | None) -> None:
    db.conversations.update_one(
        {"_id": ObjectId(conversation_id)},
        {
            "$set": {
                "pending_question": pending_question,
                "last_pending_question": pending_question,
                "updated_at": _utcnow(),
            }
        },
    )


def clear_pending_question(conversation_id: str) -> None:
    set_pending_question(conversation_id, None)


def mark_message_processed(conversation_id: str, message_id: str) -> None:
    db.conversations.update_one(
        {"_id": ObjectId(conversation_id)},
        {"$set": {"last_processed_message_id": message_id, "updated_at": _utcnow()}},
    )


def _hash_response(answer: str) -> str:
    return hashlib.sha256(answer.encode("utf-8")).hexdigest()


def is_duplicate_response(conversation_id: str, answer: str, prompt_key: str | None = None) -> bool:
    conv = get_conversation(conversation_id) or {}
    answer_hash = _hash_response(answer)
    if conv.get("last_response_hash") == answer_hash:
        return True
    if prompt_key and conv.get("last_booking_prompt") == prompt_key:
        return True
    return False


def record_assistant_response(
    conversation_id: str,
    answer: str,
    *,
    prompt_key: str | None = None,
    message_id: str | None = None,
) -> None:
    update_fields = {
        "last_response_hash": _hash_response(answer),
        "last_assistant_response": answer,
        "updated_at": _utcnow(),
    }
    if prompt_key is not None:
        update_fields["last_booking_prompt"] = prompt_key
    if message_id is not None:
        update_fields["last_processed_message_id"] = message_id

    db.conversations.update_one(
        {"_id": ObjectId(conversation_id)},
        {"$set": update_fields},
    )


def store_rag_memory(conversation_id: str, answer: str, context: str | None = None) -> None:
    """Persist last RAG answer/context for follow-ups like 'send that to john@gmail.com'."""
    update_fields = {
        "last_rag_answer": answer,
        "last_assistant_response": answer,
        "updated_at": _utcnow(),
    }
    if context:
        update_fields["last_rag_context"] = context
    db.conversations.update_one(
        {"_id": ObjectId(conversation_id)},
        {"$set": update_fields},
    )


def update_conversation_state(conversation_id: str, state_patch: dict) -> None:
    conv = get_conversation(conversation_id) or {}
    current = conv.get("conversation_state") or {}
    current.update(state_patch)
    db.conversations.update_one(
        {"_id": ObjectId(conversation_id)},
        {"$set": {"conversation_state": current, "updated_at": _utcnow()}},
    )


def set_active_flow(conversation_id: str, flow: str | None, intent: str | None = None) -> None:
    patch = {"active_flow": flow, "current_intent": intent}
    if flow is None:
        patch["suspended_flow"] = None
    update_conversation_state(conversation_id, patch)
