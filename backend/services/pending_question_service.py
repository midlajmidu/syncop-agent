"""
Pending question system for structured assistant prompts.

Every booking prompt creates a pending_question so the router can decide
whether the user's next message answers the question or starts a new intent.
"""
from datetime import datetime, timezone

from services.email_utils import parse_email_addresses
from services.option_resolver import (
    parse_option_index,
    resolve_item_by_index,
    resolve_resume_booking_choice,
)

PENDING_TYPES = {
    "resume_booking",
    "event_type_selection",
    "date_selection",
    "slot_selection",
    "name_collection",
    "email_collection",
    "booking_confirmation",
    "email_draft_confirmation",
    "email_missing_recipient",
    "email_missing_topic",
}

EMAIL_PENDING_TYPES = {
    "email_draft_confirmation",
    "email_missing_recipient",
    "email_missing_topic",
}


def build_pending_question(
    question_type: str,
    *,
    expected_answers: list[str] | None = None,
    options: list[str] | None = None,
    validation_rules: dict | None = None,
) -> dict:
    return {
        "type": question_type,
        "expected_answers": expected_answers or [],
        "options": options or [],
        "validation_rules": validation_rules or {},
        "created_at": datetime.now(timezone.utc).isoformat(),
    }


def answers_pending_question(message: str, pending_question: dict | None) -> bool:
    """Return True when the message is answering the pending question."""
    if not pending_question or not message:
        return False

    question_type = pending_question.get("type")
    if question_type not in PENDING_TYPES:
        return False

    if question_type == "resume_booking":
        return resolve_resume_booking_choice(message) is not None

    if question_type in {"event_type_selection", "slot_selection"}:
        options = pending_question.get("options") or []
        if options and resolve_item_by_index(message, options):
            return True
        if options and parse_option_index(message, len(options)):
            return True
        return _matches_expected_answers(message, pending_question.get("expected_answers", []))

    if question_type == "booking_confirmation":
        return _is_confirmation_answer(message)

    if question_type == "email_draft_confirmation":
        return _is_confirmation_answer(message) or bool(message.strip())

    if question_type == "email_missing_recipient":
        return bool(parse_email_addresses(message))

    if question_type == "email_missing_topic":
        return bool(message.strip()) and not _looks_like_new_intent(message)

    if question_type in {"name_collection", "email_collection", "date_selection"}:
        return _looks_like_field_answer(message, question_type)

    return _matches_expected_answers(message, pending_question.get("expected_answers", []))


def resolve_pending_answer(message: str, pending_question: dict) -> dict:
    """
    Resolve a pending question answer into structured data.
    Returns {"resolved": bool, "value": Any, "action": str | None}
    """
    question_type = pending_question.get("type")

    if question_type == "resume_booking":
        choice = resolve_resume_booking_choice(message)
        if choice:
            return {"resolved": True, "value": choice, "action": choice}
        return {"resolved": False, "value": None, "action": None}

    if question_type in {"event_type_selection", "slot_selection"}:
        options = pending_question.get("options") or []
        selected = resolve_item_by_index(message, options)
        if selected:
            return {"resolved": True, "value": selected, "action": "select_option"}
        return {"resolved": False, "value": None, "action": None}

    if question_type == "booking_confirmation":
        confirmation = _parse_confirmation(message)
        if confirmation is not None:
            return {"resolved": True, "value": confirmation, "action": "confirm" if confirmation else "reject"}
        return {"resolved": False, "value": None, "action": None}

    if question_type == "name_collection" and message.strip():
        return {"resolved": True, "value": message.strip(), "action": "collect_name"}

    if question_type == "email_collection" and "@" in message:
        return {"resolved": True, "value": message.strip(), "action": "collect_email"}

    if question_type == "date_selection" and message.strip():
        return {"resolved": True, "value": message.strip(), "action": "collect_date"}

    return {"resolved": False, "value": None, "action": None}


def is_email_pending_question(pending_question: dict | None) -> bool:
    if not pending_question:
        return False
    return pending_question.get("type") in EMAIL_PENDING_TYPES


def _looks_like_new_intent(message: str) -> bool:
    text = message.lower().strip()
    return text.startswith(("what", "who", "where", "how", "why", "cancel", "stop"))


def _matches_expected_answers(message: str, expected_answers: list[str]) -> bool:
    if not expected_answers:
        return False
    text = message.lower().strip()
    return any(answer.lower() in text or text in answer.lower() for answer in expected_answers)


def _looks_like_field_answer(message: str, question_type: str) -> bool:
    text = message.strip()
    if not text:
        return False

    if question_type == "email_collection":
        return "@" in text and "." in text.split("@")[-1]

    if question_type == "name_collection":
        if "?" in text:
            return False
        return len(text.split()) >= 1 and not text.lower().startswith(("what", "who", "where", "how", "why"))

    if question_type == "date_selection":
        if "?" in text:
            return False
        return any(token in text.lower() for token in (
            "today", "tomorrow", "monday", "tuesday", "wednesday",
            "thursday", "friday", "saturday", "sunday",
            "-", "/", "jan", "feb", "mar", "apr", "may", "jun",
            "jul", "aug", "sep", "oct", "nov", "dec",
        )) or any(char.isdigit() for char in text)

    return False


def _is_confirmation_answer(message: str) -> bool:
    return _parse_confirmation(message) is not None


def _parse_confirmation(message: str) -> bool | None:
    text = message.lower().strip()
    yes_tokens = {"yes", "yeah", "yep", "sure", "confirm", "confirmed", "go ahead", "ok", "okay", "please do"}
    no_tokens = {"no", "nope", "cancel", "decline", "don't", "do not"}

    if any(token in text for token in yes_tokens) and not any(token in text for token in no_tokens):
        return True
    if any(token in text for token in no_tokens) and not any(token in text for token in yes_tokens):
        return False
    return None
