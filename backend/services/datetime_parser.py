import re
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

IST = ZoneInfo("Asia/Kolkata")

WEEKDAYS = {
    "monday": 0,
    "tuesday": 1,
    "wednesday": 2,
    "thursday": 3,
    "friday": 4,
    "saturday": 5,
    "sunday": 6,
}

MONTHS = {
    "january": 1, "jan": 1,
    "february": 2, "feb": 2,
    "march": 3, "mar": 3,
    "april": 4, "apr": 4,
    "may": 5,
    "june": 6, "jun": 6,
    "july": 7, "jul": 7,
    "august": 8, "aug": 8,
    "september": 9, "sep": 9, "sept": 9,
    "october": 10, "oct": 10,
    "november": 11, "nov": 11,
    "december": 12, "dec": 12,
}


def _now_ist() -> datetime:
    return datetime.now(IST)


def _next_weekday(current: datetime, target_weekday: int) -> datetime:
    """Return the next occurrence of target_weekday (0=Mon) after current."""
    days_ahead = target_weekday - current.weekday()
    if days_ahead <= 0:
        days_ahead += 7
    return current + timedelta(days=days_ahead)


def _this_weekday(current: datetime, target_weekday: int) -> datetime:
    """
    Return this week's occurrence of target_weekday.
    If it has already passed today, return next week's.
    """
    days_ahead = target_weekday - current.weekday()
    if days_ahead < 0:
        days_ahead += 7
    return current + timedelta(days=days_ahead)


def normalize_date(text: str) -> str | None:
    """
    Convert a natural language date expression to YYYY-MM-DD (IST).

    Returns None if the date is in the past or cannot be parsed.
    """
    if not text:
        return None

    text = text.lower().strip()
    now = _now_ist()
    today = now.replace(hour=0, minute=0, second=0, microsecond=0)

    # ── Relative days ────────────────────────────────────────────────────────
    if text in ("today",):
        result = today
        return result.strftime("%Y-%m-%d")

    if text in ("tomorrow", "tmrw", "tmr"):
        return (today + timedelta(days=1)).strftime("%Y-%m-%d")

    if "day after tomorrow" in text or "day after tmrw" in text:
        return (today + timedelta(days=2)).strftime("%Y-%m-%d")

    # ── This weekend ─────────────────────────────────────────────────────────
    if "this weekend" in text or "weekend" in text:
        result = _this_weekday(today, 5)  # Saturday
        return result.strftime("%Y-%m-%d")

    # ── Next week ────────────────────────────────────────────────────────────
    if text in ("next week",):
        # Monday of next week
        days_until_monday = (7 - today.weekday()) % 7
        if days_until_monday == 0:
            days_until_monday = 7
        result = today + timedelta(days=days_until_monday)
        return result.strftime("%Y-%m-%d")

    # ── "next <weekday>" ─────────────────────────────────────────────────────
    next_match = re.search(r"next\s+(monday|tuesday|wednesday|thursday|friday|saturday|sunday)", text)
    if next_match:
        weekday_name = next_match.group(1)
        target = WEEKDAYS[weekday_name]
        result = _next_weekday(today, target)
        return result.strftime("%Y-%m-%d")

    # ── "this <weekday>" ─────────────────────────────────────────────────────
    this_match = re.search(r"this\s+(monday|tuesday|wednesday|thursday|friday|saturday|sunday)", text)
    if this_match:
        weekday_name = this_match.group(1)
        target = WEEKDAYS[weekday_name]
        result = _this_weekday(today, target)
        if result.date() < today.date():
            result = _next_weekday(today, target)
        return result.strftime("%Y-%m-%d")

    # ── Bare weekday name (e.g. "friday", "monday") ──────────────────────────
    for weekday_name, weekday_num in WEEKDAYS.items():
        if re.search(rf"\b{weekday_name}\b", text):
            result = _this_weekday(today, weekday_num)
            if result.date() <= today.date():
                result = _next_weekday(today, weekday_num)
            return result.strftime("%Y-%m-%d")

    # ── Absolute date: "June 10", "10 June", "10th June", "June 10th" ────────
    abs_match = re.search(
        r"(?:(\d{1,2})(?:st|nd|rd|th)?\s+(" + "|".join(MONTHS.keys()) + r")"
        r"|(" + "|".join(MONTHS.keys()) + r")\s+(\d{1,2})(?:st|nd|rd|th)?)",
        text
    )
    if abs_match:
        if abs_match.group(1):
            day = int(abs_match.group(1))
            month = MONTHS[abs_match.group(2)]
        else:
            day = int(abs_match.group(4))
            month = MONTHS[abs_match.group(3)]

        year = now.year
        try:
            candidate = datetime(year, month, day, tzinfo=IST)
            if candidate.date() < today.date():
                candidate = datetime(year + 1, month, day, tzinfo=IST)
            return candidate.strftime("%Y-%m-%d")
        except ValueError:
            return None

    # ── ISO format YYYY-MM-DD ────────────────────────────────────────────────
    iso_match = re.match(r"(\d{4})-(\d{2})-(\d{2})", text)
    if iso_match:
        try:
            candidate = datetime(
                int(iso_match.group(1)),
                int(iso_match.group(2)),
                int(iso_match.group(3)),
                tzinfo=IST
            )
            if candidate.date() < today.date():
                return None  # Past date
            return candidate.strftime("%Y-%m-%d")
        except ValueError:
            return None

    # ── DD/MM/YYYY or MM/DD/YYYY ─────────────────────────────────────────────
    slash_match = re.match(r"(\d{1,2})[/\-](\d{1,2})(?:[/\-](\d{4}))?", text)
    if slash_match:
        d, m = int(slash_match.group(1)), int(slash_match.group(2))
        y = int(slash_match.group(3)) if slash_match.group(3) else now.year
        try:
            candidate = datetime(y, m, d, tzinfo=IST)
            if candidate.date() < today.date():
                return None
            return candidate.strftime("%Y-%m-%d")
        except ValueError:
            return None

    # ── LLM Fallback for complex natural language dates ────────────────────────
    try:
        from services.ollama_service import chat
        current_time_str = now.strftime("%A, %Y-%m-%d")
        prompt = f"""You are a date parsing assistant.
Current Date: {current_time_str} (IST)

Convert the natural language date expression "{text}" to a date string in YYYY-MM-DD format.
Rules:
- If the date is relative (e.g. "next Friday", "in 3 days", "three weeks from now", "first Monday of next month"), calculate it relative to the Current Date.
- Return ONLY the date string in YYYY-MM-DD format (e.g. "2026-06-15").
- If the date has already passed or cannot be determined, return the word "none".
- Return ONLY the date or "none". No other text, no explanation, and no markdown."""
        
        content = chat("normalize_date", [{"role": "user", "content": prompt}])
        content = content.strip().lower()
        
        match = re.match(r"(\d{4})-(\d{2})-(\d{2})", content)
        if match:
            candidate_str = match.group(0)
            candidate = datetime.strptime(candidate_str, "%Y-%m-%d").replace(tzinfo=IST)
            if candidate.date() >= today.date():
                return candidate_str
    except Exception as e:
        print(f"LLM Date normalization error: {e}")

    return None


def is_past_date(date_str: str) -> bool:
    """Return True if date_str (YYYY-MM-DD) is in the past (IST)."""
    try:
        candidate = datetime.strptime(date_str, "%Y-%m-%d").replace(tzinfo=IST)
        return candidate.date() < _now_ist().date()
    except Exception:
        return False