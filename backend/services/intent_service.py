"""
Intent classification — always evaluated before booking logic.

Uses high-confidence rule matching first, then LLM fallback for ambiguous cases.
"""
import re

from services.ollama_service import chat
from services.pending_question_service import answers_pending_question, is_email_pending_question

VALID_INTENTS = {
    "greeting",
    "identity",
    "thanks",
    "goodbye",
    "booking_start",
    "booking_continue",
    "booking_cancel",
    "booking_reply",
    "booking_update",
    "document_query",
    "general_query",
    "human_handoff",
    "unsupported",
    "calendar",
    "event_types",
    "weather",
    "datetime",
    "email_send",
    "email_reply",
    "email_modify",
    "email_confirm",
    "email_cancel",
}

GREETING_RE = re.compile(
    r"^(hi|hello|hey|hiya|howdy|good\s+(morning|afternoon|evening|night)|greetings)\b",
    re.I,
)
IDENTITY_RE = re.compile(
    r"\b(who are you|what are you|what can you do|what do you do|your name|about yourself)\b",
    re.I,
)
THANKS_RE = re.compile(r"\b(thanks|thank you|thx|appreciate it|much appreciated)\b", re.I)
GOODBYE_RE = re.compile(r"\b(bye|goodbye|see you|talk later|good night)\b", re.I)
HANDOFF_RE = re.compile(
    r"\b(talk to (a )?human|human (agent|representative|support)|speak to (a )?person|"
    r"real (person|human)|transfer me|connect me to support|customer support|live agent)\b",
    re.I,
)
BOOKING_START_RE = re.compile(
    r"\b(book|schedule|set up|arrange|make)\b.*\b(meeting|appointment|call|slot|session|demo)\b|"
    r"\b(book a|schedule a|want to book|need to book|book me)\b",
    re.I,
)
BOOKING_CONTINUE_RE = re.compile(
    r"\b(continue|resume|carry on|go ahead|pick up where|where we left off|previous booking)\b",
    re.I,
)
BOOKING_CANCEL_RE = re.compile(
    r"\b(cancel (the )?booking|stop booking|abort booking|forget (the )?booking|exit booking)\b",
    re.I,
)
CALENDAR_RE = re.compile(
    r"\b(availability|available (times|slots|timings)|what times?|what timings?|"
    r"when are you free|when are you available|open slots?|show.*slots?|calendar|list.*times?)\b",
    re.I,
)
EVENT_TYPES_RE = re.compile(
    r"\b(meeting types?|event types?|what (meetings|sessions) can i book|types of meetings)\b",
    re.I,
)
DOCUMENT_QUERY_RE = re.compile(
    r"\b(who is|who are|what is|what are|where is|where are|how much|how many|"
    r"pricing|price|cost|services? offered|company address|address|tell me about|"
    r"do you offer|what do you offer|information about|details about)\b",
    re.I,
)
WEATHER_RE = re.compile(
    r"\b(weather|temperature|forecast|rain|humidity|climate)\b|"
    r"\b(will it rain|going to rain|how hot|how cold)\b",
    re.I,
)
DATETIME_RE = re.compile(
    r"\b(what time is it|current time|what('s| is) the date|today('s)? date|what day is it)\b",
    re.I,
)
EMAIL_SEND_RE = re.compile(
    r"\b(send (an? )?email|email someone|compose (an? )?email|mail this person|send mail|write an email|"
    r"email our|send our|mail our|email (the |a )?\w+ (to|about))\b",
    re.I,
)
EMAIL_MODIFY_RE = re.compile(
    r"\b(change subject|update subject|edit subject|add cc|add bcc|update (the )?message|change (the )?body)\b",
    re.I,
)
EMAIL_CONFIRM_RE = re.compile(
    r"^(yes|yeah|yep|sure|send|confirm|proceed|send it|go ahead|ok|okay|please send|send now)\.?$",
    re.I,
)
EMAIL_CANCEL_RE = re.compile(
    r"\b(cancel email|stop email|abort email|don't send|do not send|never mind|forget (the )?email)\b",
    re.I,
)


def detect_intent(
    question: str,
    booking_active: bool = False,
    pending_question: dict | None = None,
    email_active: bool = False,
) -> str:
    """
    Classify the latest user message.

    The latest message always has priority over booking state. When a pending
    question exists and the message clearly answers it, classify as booking_reply.
    """
    if not question or not question.strip():
        return "unsupported"

    text = question.strip()

    # PRIORITY 1: Latest user message — conversational & knowledge intents always win.
    priority_intent = _priority_intent(text)
    if priority_intent:
        return priority_intent

    # PRIORITY 2: Explicit answers to a pending assistant question.
    if pending_question and answers_pending_question(text, pending_question):
        if is_email_pending_question(pending_question):
            return "email_reply"
        return "booking_reply"

    rule_intent = _rule_based_intent(
        text,
        booking_active=booking_active,
        email_active=email_active,
    )
    if rule_intent:
        return rule_intent

    return _llm_classify_intent(
        text,
        booking_active=booking_active,
        email_active=email_active,
    )


def _priority_intent(question: str) -> str | None:
    """High-priority intents that must never be blocked by workflow state."""
    if GREETING_RE.search(question) and not DOCUMENT_QUERY_RE.search(question):
        return "greeting"
    if IDENTITY_RE.search(question):
        return "identity"
    if THANKS_RE.search(question):
        return "thanks"
    if GOODBYE_RE.search(question):
        return "goodbye"
    if HANDOFF_RE.search(question):
        return "human_handoff"
    if EMAIL_CANCEL_RE.search(question):
        return "email_cancel"
    if BOOKING_CANCEL_RE.search(question):
        return "booking_cancel"
    if WEATHER_RE.search(question):
        return "weather"
    if DATETIME_RE.search(question):
        return "datetime"
    if EMAIL_SEND_RE.search(question):
        return "email_send"
    if DOCUMENT_QUERY_RE.search(question):
        return "document_query"
    return None


def _rule_based_intent(
    question: str,
    booking_active: bool,
    email_active: bool = False,
) -> str | None:
    if BOOKING_CONTINUE_RE.search(question):
        return "booking_continue"

    if EMAIL_SEND_RE.search(question):
        return "email_send"

    if email_active:
        if EMAIL_CONFIRM_RE.match(question.strip()):
            return "email_confirm"
        if EMAIL_MODIFY_RE.search(question):
            return "email_modify"

    if booking_active:
        if CALENDAR_RE.search(question):
            return "calendar"
        if EVENT_TYPES_RE.search(question):
            return "event_types"
        if _looks_like_booking_field_update(question):
            return "booking_update"

    if BOOKING_START_RE.search(question):
        return "booking_start"

    if email_active:
        return "email_reply"

    short = question.lower().strip()
    if booking_active and len(short.split()) <= 4:
        if re.fullmatch(r"\d{1,2}[.]?", short) or re.search(
            r"\b(option|choice|number|first|second|third|fourth|fifth)\b", short, re.I
        ):
            return "booking_reply"
        if re.search(r"\b\d{1,2}:\d{2}\b|\b\d{1,2}\s*(am|pm)\b", short, re.I):
            return "booking_reply"

    return None


def _llm_classify_intent(
    question: str,
    booking_active: bool,
    email_active: bool = False,
) -> str:
    flow_context = []
    if booking_active:
        flow_context.append("The user is currently inside an active booking flow.")
    if email_active:
        flow_context.append("The user is currently composing an email.")
    if not flow_context:
        flow_context.append("No booking or email flow is currently active.")
    booking_context = " ".join(flow_context)

    prompt = f"""Classify the user's message into exactly one intent.

{booking_context}

Allowed intents:
- greeting
- identity
- thanks
- goodbye
- booking_start
- booking_continue
- booking_cancel
- booking_reply
- booking_update
- document_query
- general_query
- human_handoff
- unsupported
- calendar
- event_types
- weather
- datetime
- email_send
- email_reply
- email_modify
- email_confirm
- email_cancel

Rules:
- document_query: questions about company info, people, services, pricing, policies, or uploaded knowledge.
- booking_reply: short answers that continue an in-progress booking (numbers, times, names, emails, yes/no).
- booking_update: user provides or changes booking fields (date, time, name, email, event type) during active booking.
- booking_start: user wants to begin scheduling.
- booking_continue: user wants to resume a paused booking.
- greeting/identity/thanks/goodbye/human_handoff: conversational, not knowledge lookups.
- calendar/event_types: only when the user is asking about availability or meeting types during booking.
- weather: any question about weather, temperature, rain, humidity, or forecasts.
- datetime: questions about the current date or time.
- email_send: user wants to compose and send an email (including "email our pricing to X").
- email_reply: user is providing missing info for an in-progress email draft.
- email_modify: user wants to edit the current email draft (subject, body, cc).
- email_confirm: user confirms sending the prepared email draft.
- email_cancel: user wants to cancel the email flow.
- general_query: other questions outside documents/booking/tools.
- unsupported: empty, meaningless, or unintelligible input.

Return ONLY the intent label. No punctuation. No explanation.

User message:
{question}"""

    raw = chat("detect_intent", [{"role": "user", "content": prompt}], temperature=0.0)
    cleaned = _strip_think_tags(raw).strip().lower().replace(" ", "_")

    for intent in VALID_INTENTS:
        if cleaned == intent or cleaned.endswith(intent):
            return intent

    if cleaned in {"qa", "knowledge", "rag"}:
        return "document_query"
    if cleaned == "booking":
        return "booking_start" if not booking_active else "booking_reply"

    return "document_query" if "?" in question else "general_query"


def _strip_think_tags(text: str) -> str:
    pattern = "<" + "think" + r">.*?</" + "think" + ">"
    return re.sub(pattern, "", text, flags=re.DOTALL | re.IGNORECASE).strip()


def _looks_like_booking_field_update(question: str) -> bool:
    if re.search(r"[\w.+-]+@[\w.-]+\.[a-zA-Z]{2,}", question):
        return True
    if re.search(r"\b(tomorrow|today|monday|tuesday|wednesday|thursday|friday|saturday|sunday)\b", question, re.I):
        return True
    if re.search(r"\b\d{1,2}:\d{2}\b|\b\d{1,2}\s*(am|pm)\b", question, re.I):
        return True
    if re.search(r"\b(my name is|i am|i'm|email is|call me)\b", question, re.I):
        return True
    return False
