"""
Deterministic numeric and ordinal option resolution.

Used before LLM fallbacks so selections like "1", "option 3", and "third"
resolve reliably without re-prompting.
"""
import re

ORDINAL_WORDS: dict[str, int] = {
    "first": 1,
    "1st": 1,
    "one": 1,
    "second": 2,
    "2nd": 2,
    "two": 2,
    "third": 3,
    "3rd": 3,
    "three": 3,
    "fourth": 4,
    "4th": 4,
    "four": 4,
    "fifth": 5,
    "5th": 5,
    "five": 5,
    "sixth": 6,
    "6th": 6,
    "six": 6,
    "seventh": 7,
    "7th": 7,
    "seven": 7,
    "eighth": 8,
    "8th": 8,
    "eight": 8,
    "ninth": 9,
    "9th": 9,
    "nine": 9,
    "tenth": 10,
    "10th": 10,
    "ten": 10,
}

CONTINUE_PHRASES = (
    "continue",
    "resume",
    "go ahead",
    "previous booking",
    "previous",
    "carry on",
    "the same",
    "keep",
    "same booking",
    "where i left off",
    "left off",
)

NEW_BOOKING_PHRASES = (
    "new booking",
    "start over",
    "restart",
    "fresh booking",
    "start new",
    "start fresh",
    "from scratch",
    "different booking",
)


def parse_option_index(message: str, max_options: int) -> int | None:
    """Return a 1-based option index or None."""
    if not message or max_options < 1:
        return None

    text = message.lower().strip()
    text = re.sub(r"[.!?,;:]+$", "", text).strip()

    match = re.search(r"\b(?:option|choice|number|pick|select|#)\s*(\d+)\b", text)
    if match:
        index = int(match.group(1))
        if 1 <= index <= max_options:
            return index

    if re.fullmatch(r"\d+", text):
        index = int(text)
        if 1 <= index <= max_options:
            return index

    for word, index in ORDINAL_WORDS.items():
        if re.search(rf"\b{re.escape(word)}\b", text):
            if 1 <= index <= max_options:
                return index

    return None


def resolve_resume_booking_choice(message: str) -> str | None:
    """
    Resolve resume vs new booking choice.
    Returns 'continue', 'new', or None when unclear.
    """
    if not message:
        return None

    text = message.lower().strip()
    text = re.sub(r"[.!?,;:]+$", "", text).strip()

    if text in {"1", "#1"}:
        return "continue"
    if text in {"2", "#2"}:
        return "new"

    index = parse_option_index(message, 2)
    if index == 1:
        return "continue"
    if index == 2:
        return "new"

    wants_continue = any(phrase in text for phrase in CONTINUE_PHRASES)
    wants_new = any(phrase in text for phrase in NEW_BOOKING_PHRASES)

    if text in {"yes", "yeah", "yep", "sure", "ok", "okay"}:
        wants_continue = True
    if text in {"no", "nope"}:
        wants_new = True

    if wants_continue and not wants_new:
        return "continue"
    if wants_new and not wants_continue:
        return "new"
    return None


def resolve_item_by_index(message: str, items: list[str]) -> str | None:
    """Pick an item from a list using numeric/ordinal selection."""
    if not items:
        return None

    index = parse_option_index(message, len(items))
    if index is not None:
        return items[index - 1]

    text = message.lower().strip()
    for item in items:
        item_lower = item.lower()
        if item_lower == text or item_lower in text or text in item_lower:
            return item

    normalized = _normalise_time_text(text)
    if normalized:
        for item in items:
            if _normalise_time_text(item) == normalized:
                return item
            if normalized in _normalise_time_text(item):
                return item

    return None


def _normalise_time_text(value: str) -> str:
    value = value.lower().strip()
    value = re.sub(r"\s+", " ", value)
    value = value.replace(".", "")
    value = re.sub(r"\b(am|pm)\b", r" \1", value)
    value = re.sub(r"\s+", " ", value).strip()
    return value.lstrip("0")
