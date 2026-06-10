"""
Unified conversation memory and flow state for the SyncOps Agent.

Tracks active/suspended flows, RAG memory, and provides helpers for
slot-filling and missing-field calculation.
"""
from datetime import datetime, timezone

from logger import logger

BOOKING_FIELD_ORDER = ("event_type", "date", "time", "name", "email")

CONTINUATION_PHRASES = (
    "continue",
    "continue booking",
    "resume",
    "resume booking",
    "go ahead",
    "carry on",
    "pick up where",
    "previous booking",
    "1",
    "yes",
)


def empty_conversation_state() -> dict:
    return {
        "active_flow": None,
        "suspended_flow": None,
        "current_intent": None,
        "last_answer": None,
        "last_rag_context": None,
        "last_rag_answer": None,
        "last_user_goal": None,
        "last_assistant_response": None,
    }


def build_conversation_state(conversation: dict) -> dict:
    """Build unified state view from a MongoDB conversation document."""
    state = empty_conversation_state()
    state.update(conversation.get("conversation_state") or {})

    if conversation.get("booking_active"):
        state["active_flow"] = "booking"
    elif conversation.get("email_active"):
        state["active_flow"] = "email"
    elif conversation.get("suspended_booking"):
        state["suspended_flow"] = "booking"

    state["last_rag_context"] = conversation.get("last_rag_context") or state.get("last_rag_context")
    state["last_rag_answer"] = conversation.get("last_rag_answer") or state.get("last_rag_answer")
    state["last_assistant_response"] = conversation.get("last_assistant_response")
    return state


def get_missing_booking_fields(booking_data: dict) -> list[str]:
    """Return missing booking fields in priority order."""
    missing = []
    for field in BOOKING_FIELD_ORDER:
        if field == "time":
            if not booking_data.get("time"):
                missing.append("time")
        elif not booking_data.get(field):
            missing.append(field)
    return missing


def compute_booking_stage(booking_data: dict) -> str:
    """Derive booking stage from collected fields (not from a rigid step counter)."""
    missing = get_missing_booking_fields(booking_data)
    if not missing:
        return "confirming"
    stage_map = {
        "event_type": "selecting_event_type",
        "date": "collecting_date",
        "time": "selecting_slot",
        "name": "collecting_name",
        "email": "collecting_email",
    }
    return stage_map.get(missing[0], "collecting")


def is_continuation_message(message: str) -> bool:
    """True when the message is only about resuming, not providing new data."""
    text = message.lower().strip().rstrip(".!?")
    return text in CONTINUATION_PHRASES or text in {"option 1", "the same", "same one"}


def is_availability_query(message: str) -> bool:
    import re
    return bool(re.search(
        r"\b(what timings?|available times?|availability|what times?|show.*slots?|"
        r"when are you (free|available)|open slots?|list.*slots?)\b",
        message,
        re.I,
    ))


def log_agent_transition(
    *,
    question: str,
    intent: str,
    active_flow: str | None,
    booking_before: dict | None = None,
    booking_after: dict | None = None,
    email_before: dict | None = None,
    email_after: dict | None = None,
    extracted_fields: dict | None = None,
    missing_fields: list | None = None,
    rag_context: str | None = None,
    route: str | None = None,
) -> None:
    logger.info(
        "STATE_TRANSITION",
        extra={
            "INTENT": intent,
            "ACTIVE_FLOW": active_flow,
            "QUESTION": question,
            "BOOKING_STATE_BEFORE": booking_before,
            "BOOKING_STATE_AFTER": booking_after,
            "EMAIL_STATE_BEFORE": email_before,
            "EMAIL_STATE_AFTER": email_after,
            "EXTRACTED_FIELDS": extracted_fields,
            "MISSING_FIELDS": missing_fields,
            "RAG_CONTEXT": (rag_context[:200] + "...") if rag_context and len(rag_context) > 200 else rag_context,
            "FINAL_ROUTE": route,
        },
    )


def utcnow_iso() -> str:
    return datetime.now(timezone.utc).isoformat()
