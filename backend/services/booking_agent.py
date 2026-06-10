import re
import json
from services.ollama_service import chat

from services.datetime_parser import normalize_date
from services.option_resolver import resolve_item_by_index


# ─── Helpers ─────────────────────────────────────────────────────────────────


def _extract_json(text: str) -> dict | None:
    """
    Try to extract the first JSON object found in a string.
    Handles cases where the LLM wraps JSON in markdown code fences.
    """
    text = re.sub(r"```(?:json)?", "", text).strip()

    try:
        return json.loads(text)
    except Exception:
        pass

    match = re.search(r"\{.*?\}", text, re.DOTALL)
    if match:
        try:
            return json.loads(match.group())
        except Exception:
            pass

    return None


def _llm(prompt: str, user_id: str = None) -> str:
    """Call Ollama and return cleaned output."""
    return chat("booking_agent", [{"role": "user", "content": prompt}], user_id=user_id)


def _normalise_slot(slot: str) -> str:
    """Normalise a display slot string for loose comparison (e.g. '09:00 AM' → '9:00 am')."""
    return slot.strip().lower().lstrip("0")


# ─── Entity Extraction ────────────────────────────────────────────────────────

def extract_booking_entities(
    question: str,
    event_types: list[str],
    last_assistant_message: str = None,
    user_id: str = None,
) -> dict:
    """
    Extract booking fields from a user message using the LLM.
    """
    event_list = "\n".join(f"- {e}" for e in event_types)

    user_context = ""
    if user_id:
        from database.mongodb import db
        from bson import ObjectId
        try:
            user_doc = db.users.find_one({"_id": ObjectId(user_id)})
            if user_doc:
                user_context = f"\nUser Profile details:\n- name: {user_doc.get('name', 'null')}\n- email: {user_doc.get('email', 'null')}\n"
        except Exception:
            pass

    prompt = f"""You are a booking extraction engine.

Available meeting types:
{event_list}
{user_context}
Extract booking information from the user message below.

Rules:
- event_type: must exactly match one of the available meeting types above, or null
- date: extract as written (e.g. "tomorrow", "next friday", "June 10") or null
- time: extract as written (e.g. "10 AM", "14:00") or null
- time_period: extract broad time references (e.g. "morning", "afternoon", "evening", "night", "after lunch") or null
- duration: extract mentioned durations (e.g. "30", "60 minutes") or null
- name: full name if mentioned, or null. If the user corrects or mentions their name, capture it.
- email: email address if mentioned, or null. If user says "use my email" or "use my previous email", map it to the User Profile Email if available in the details above.

Return ONLY a valid JSON object. No explanation. No markdown.

Schema:
{{
    "event_type": null,
    "date": null,
    "time": null,
    "time_period": null,
    "duration": null,
    "name": null,
    "email": null
}}

User Message:
{question}"""

    raw = _llm(prompt, user_id=user_id)
    result = _extract_json(raw)

    if result is None:
        result = {
            "event_type": None,
            "date": None,
            "time": None,
            "time_period": None,
            "duration": None,
            "name": None,
            "email": None,
        }

    # Validate email
    email = result.get("email")
    if email and not re.match(r"[^@]+@[^@]+\.[^@]+", str(email)):
        result["email"] = None

    # Normalize date
    date_raw = result.get("date")
    if date_raw:
        normalized = normalize_date(str(date_raw))
        result["date"] = normalized

    # ── Stage 2: Fuzzy event type resolution ──────────────────────────────────
    # If the standard extraction couldn't pin an exact event type name, use a
    # dedicated resolver that understands ordinals, partial names, and references.
    if not result.get("event_type"):
        resolved = resolve_item_by_index(question, event_types)
        if not resolved:
            resolved = resolve_event_type_from_message(
                question, event_types, last_assistant_message, user_id=user_id
            )
        if resolved:
            result["event_type"] = resolved

    return {
        "event_type": result.get("event_type"),
        "date": result.get("date"),
        "time": result.get("time"),
        "time_period": result.get("time_period"),
        "duration": result.get("duration"),
        "name": result.get("name"),
        "email": result.get("email"),
    }


# ─── Fuzzy Event Type Resolution ──────────────────────────────────────────────

def resolve_event_type_from_message(
    user_message: str,
    event_types: list[str],
    last_assistant_message: str = None,
    user_id: str = None,
) -> str | None:
    """
    Map any natural language reference to a specific event type name.

    Handles:
    - Ordinals:          "1", "first", "second", "the first one"
    - Partial names:     "demo", "30 minute", "30 min"
    - Descriptions:      "the shorter one", "the long meeting"
    - Pronouns:          "that one", "the one you mentioned"

    Uses the previous assistant message as context because it typically
    contains the numbered list the user is referring to.
    No hardcoded mappings — pure LLM reasoning.
    """
    if not event_types:
        return None

    numbered_list = "\n".join(f"{i + 1}. {e}" for i, e in enumerate(event_types))

    context_section = ""
    if last_assistant_message:
        context_section = f"""
Previous assistant message (this is what the user is responding to):
\"\"\"{last_assistant_message}\"\"\"
"""

    prompt = f"""You are a meeting type selection assistant.

Available meeting types (numbered list):
{numbered_list}
{context_section}
The user replied: "{user_message}"

Your task: Figure out which meeting type the user is selecting.

Rules:
- The user may say a number ("1", "2"), ordinal word ("first", "second"), partial name ("demo", "30 minute"), or a description ("the shorter one", "the quick one").
- If they say "first" or "1" → return option 1.
- If they say "second" or "2" → return option 2.
- Match partial names case-insensitively.
- Use the previous assistant message for context if needed.
- Return ONLY the exact meeting type name from the list above (copy it exactly).
- If you cannot determine which one the user means, return the word: null

Return ONLY the exact meeting type name or null. No explanation."""

    raw = _llm(prompt, user_id=user_id).strip()

    if not raw or raw.lower() == "null":
        return None

    # Verify the returned value actually exists in the list
    raw_lower = raw.lower()
    for et in event_types:
        if et.lower() == raw_lower or et.lower() in raw_lower or raw_lower in et.lower():
            return et

    return None


# ─── State Merging ────────────────────────────────────────────────────────────

def merge_booking_state(existing: dict, new_data: dict) -> dict:
    """Merge new extracted data into existing booking state, never overwriting with None."""
    merged = existing.copy()
    for key, value in new_data.items():
        if value is not None and value != "":
            merged[key] = value
    return merged


# ─── Slot Resolution ──────────────────────────────────────────────────────────

def resolve_slot_selection(user_message: str, available_slots: list[str], user_id: str = None) -> str | None:
    """
    Map a natural language slot choice to one of the available slots.

    Handles:
    - Numbers:     "1", "2", "option 3"
    - Ordinals:    "first", "second", "third"
    - Times:       "10 AM", "10:30", "around noon"
    - Descriptors: "morning", "afternoon", "earliest"

    Returns the matched slot string (e.g. "10:00 AM") or None.
    """
    if not available_slots:
        return None

    numeric_match = resolve_item_by_index(user_message, available_slots)
    if numeric_match:
        return numeric_match

    numbered_slots = "\n".join(f"{i + 1}. {slot}" for i, slot in enumerate(available_slots))

    prompt = f"""You are a slot selection assistant.
Here are the available time slots:
{numbered_slots}

The user said: "{user_message}"

Identify which slot the user is selecting.
Rules:
- The user might select by slot number (e.g. "1", "the first one", "second slot"), by direct time (e.g. "10:00", "11:30 AM"), or by relative/fuzzy reference ("the earlier one", "first slot").
- Return ONLY the exact slot string (e.g. "10:00 AM") copied exactly from the list.
- If "first" or "1" -> return option 1
- If "second" or "2" -> return option 2
- If the user says "morning", "afternoon", "evening", "around lunch",
  "later", "earlier", or any non-specific time period,
  return ONLY: null

- Do NOT choose a slot on the user's behalf.

- If the user specifies an exact time:
  - Return the exact matching slot only.
  - If no exact matching slot exists, return ONLY: null

- Never select the closest slot.
- Never infer a slot from a vague time period.
- Never guess.
- If the user's input does not match any slot or is ambiguous, return the word: null

Return ONLY the exact slot string or null. No other words. No markdown."""

    raw = _llm(prompt, user_id=user_id).strip()
    if raw.lower() == "null" or not raw:
        return None

    for slot in available_slots:
        if slot.lower() in raw.lower() or raw.lower() in slot.lower():
            return slot

    return None


def filter_slots_by_period(user_message: str, available_slots: list[str], user_id: str = None) -> list[str]:
    """
    Given a user message describing a broad time period (e.g. "morning", "afternoon", "after lunch", "evening")
    and a list of available slot strings (e.g. ["09:00 AM", "12:00 PM", "03:00 PM"]),
    use the LLM to classify and return only the slots that fall into that period.
    
    Returns a list of matching slot strings.
    """
    if not available_slots:
        return []

    slots_str = ", ".join(available_slots)
    prompt = f"""You are a time period slot filtering assistant.
The user wants to filter available slots by a general time period.
Available slots: {slots_str}
User query: "{user_message}"

Filter the available slots to only include the ones that match the user's requested period (e.g. morning, afternoon, evening, night, after lunch, late afternoon, early morning, lunch time, etc.).
Rules:
- Return ONLY a valid JSON list containing a subset of the available slots strings (e.g. ["12:00 PM", "01:30 PM"]).
- The slot strings MUST match the input slots EXACTLY.
- If the user query is NOT asking for a general time period or if no slots match, return an empty JSON list: [].
- Do NOT return any explanation, code blocks, or markdown. Only return the JSON list."""

    raw = _llm(prompt, user_id=user_id)
    matched = _extract_json(raw)
    if isinstance(matched, list):
        return [s for s in matched if s in available_slots]
    return []


# ─── AI Replies ───────────────────────────────────────────────────────────────

def generate_booking_question(
    booking_data: dict, missing_fields: list[str], event_types: list[str], user_id: str = None
) -> str:
    """Ask naturally for the next missing field."""
    event_list = "\n".join(f"- {e}" for e in event_types)

    prompt = f"""You are a friendly AI booking assistant for a business.

Current booking information collected so far:
{json.dumps(booking_data, indent=2)}

Still missing:
{missing_fields}

Available meeting types:
{event_list}

Ask naturally and conversationally for ALL the missing pieces of information.
You can combine them into a single friendly message.
Do not invent or assume any data."""

    return _llm(prompt, user_id=user_id)


def generate_slot_prompt(
    available_slots: list[str], date_str: str, event_type: str, user_id: str = None
) -> str:
    """Generate a message presenting ALL available slots to the user as a numbered list."""
    from datetime import datetime

    try:
        parsed = datetime.strptime(date_str, "%Y-%m-%d")
        friendly_date = parsed.strftime("%A, %B %d")
    except Exception:
        friendly_date = date_str

    numbered_slots = "\n".join(f"  {i+1}. {s}" for i, s in enumerate(available_slots))

    prompt = f"""You are a friendly AI booking assistant.

The user wants to book a "{event_type}" on {friendly_date}.

Here are ALL available time slots from Calendly (IST):
{numbered_slots}

Present every slot above as a numbered list exactly as shown.
Ask the user to pick a slot by number or by time (e.g. "I'll take option 2" or "10:30 AM").
Be conversational and brief. Do not omit, summarise or group any slots."""

    return _llm(prompt, user_id=user_id)


def generate_confirmation_message(booking_data: dict, user_id: str = None) -> str:
    """Generate a summary confirmation message before creating the booking."""
    prompt = f"""You are a friendly AI booking assistant.

The user has provided all booking details:

Meeting Type: {booking_data.get('event_type')}
Date: {booking_data.get('date')}
Time: {booking_data.get('time')} (IST)
Name: {booking_data.get('name')}
Email: {booking_data.get('email')}

Write a clear, friendly confirmation summary and ask: "Shall I confirm this booking?"

Be concise. Use bullet points or a clean layout."""

    return _llm(prompt, user_id=user_id)


def generate_success_message(booking_data: dict, booking_url: str, user_id: str = None) -> str:
    """Generate a success message after the booking link is created."""
    prompt = f"""You are a friendly AI booking assistant.

The booking has been successfully created. Provide the user with the following details:

Meeting Type: {booking_data.get('event_type')}
Date: {booking_data.get('date')}
Time: {booking_data.get('time')} (IST)
Name: {booking_data.get('name')}
Email: {booking_data.get('email')}
Booking Link: {booking_url}

Write a warm success message. Tell the user to click the booking link to finalise their slot
(it's a secure single-use link). Be brief and professional."""

    return _llm(prompt, user_id=user_id)


def detect_confirmation(user_message: str, user_id: str = None) -> bool | None:
    """
    Detect whether the user is confirming or cancelling.
    Returns True (yes), False (no/cancel), or None (unclear).
    """
    prompt = f"""The user was asked to confirm a booking. They responded: "{user_message}"

Did they confirm (yes) or reject/cancel/decline (no)?
Return ONLY "yes" if they confirmed, "no" if they rejected/cancelled/declined, or "null" if it is unclear.
No explanation. No markdown."""

    result = _llm(prompt, user_id=user_id).strip().lower()
    if "yes" in result:
        return True
    if "no" in result:
        return False
    return None


def detect_cancellation(
    user_message: str, last_assistant_message: str = None, user_id: str = None
) -> bool:
    """
    Detect whether the user wants to cancel or exit the booking flow.
    """
    context_section = ""
    if last_assistant_message:
        context_section = f'\nPrevious assistant message: "{last_assistant_message}"'

    prompt = f"""The user is currently in a booking flow.{context_section}
User said: "{user_message}"

Did the user explicitly or implicitly express a desire to cancel, exit, stop, or abort the booking process?
Consider phrases like "I changed my mind", "forget it", "let's not", "actually skip it", "I don't want to anymore".
Return ONLY "yes" or "no". Do not explain."""

    result = _llm(prompt, user_id=user_id).strip().lower()
    return "yes" in result


def generate_booking_error(error_context: str, user_id: str = None) -> str:
    """Generate a friendly conversational error response using the LLM."""
    prompt = f"""You are a friendly AI booking assistant.
An error or issue occurred while booking:
{error_context}

Please explain this issue to the user conversationally and politely. Suggest trying again or providing alternative input.
Be brief and professional."""
    return _llm(prompt, user_id=user_id)