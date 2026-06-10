import os
import time
import requests
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo
from requests.exceptions import Timeout, RequestException
from config import settings

IST = ZoneInfo("Asia/Kolkata")

def get_headers():
    return {
        "Authorization": f"Bearer {settings.CALENDLY_TOKEN}",
        "Content-Type": "application/json"
    }

def _make_calendly_request(method: str, endpoint: str, **kwargs) -> dict | None:
    url = f"https://api.calendly.com/{endpoint}"
    kwargs.setdefault("timeout", 30)
    kwargs.setdefault("headers", get_headers())
    
    start_time = time.time()
    try:
        if method.upper() == "GET":
            response = requests.get(url, **kwargs)
        else:
            response = requests.post(url, **kwargs)
            
        elapsed = time.time() - start_time
        print(f"[Calendly API] {method} /{endpoint} - Status: {response.status_code} - Time: {elapsed:.2f}s")
        
        if response.status_code not in (200, 201):
            print(f"[Calendly API] Error Response: {response.text}")
            return None
            
        return response.json()
        
    except Timeout:
        elapsed = time.time() - start_time
        print(f"[Calendly API] Timeout ({elapsed:.2f}s) calling {method} /{endpoint}")
        return None
    except RequestException as e:
        elapsed = time.time() - start_time
        print(f"[Calendly API] RequestException calling {method} /{endpoint}: {e} - Time: {elapsed:.2f}s")
        return None
    except Exception as e:
        elapsed = time.time() - start_time
        print(f"[Calendly API] Unexpected Exception calling {method} /{endpoint}: {e} - Time: {elapsed:.2f}s")
        return None

# ─── Availability Schedule ───────────────────────────────────────────────────

def get_availability():
    data = _make_calendly_request("GET", "user_availability_schedules", params={"user": settings.CALENDLY_USER_URI})
    return data if data else {}


def get_today_availability():
    data = get_availability()
    today = datetime.now(IST).strftime("%A").lower()
    if not data:
        return {"day": today, "intervals": []}

    rules = data.get("collection", [{}])[0].get("rules", [])
    for rule in rules:
        if rule.get("wday") == today:
            return {"day": today, "intervals": rule.get("intervals", [])}

    return {"day": today, "intervals": []}


# ─── Event Types ─────────────────────────────────────────────────────────────

_EVENT_TYPES_CACHE = None
_EVENT_TYPES_CACHE_TIME = 0
CACHE_TTL = 300  # 5 minutes

def get_event_types():
    global _EVENT_TYPES_CACHE, _EVENT_TYPES_CACHE_TIME
    if _EVENT_TYPES_CACHE and time.time() - _EVENT_TYPES_CACHE_TIME < CACHE_TTL:
        return _EVENT_TYPES_CACHE

    data = _make_calendly_request("GET", "event_types", params={"user": settings.CALENDLY_USER_URI})
    if data:
        _EVENT_TYPES_CACHE = data
        _EVENT_TYPES_CACHE_TIME = time.time()
        return data
    return {}


def get_event_type_names() -> list[str]:
    result = get_event_types()
    if not result:
        return []
    return [
        event.get("name")
        for event in result.get("collection", [])
        if event.get("active", True)
    ]


def get_event_types_summary() -> list[dict]:
    """
    Returns a rich list of all active event types with name, duration (minutes),
    and description so the agent can present full details to the user.
    """
    result = get_event_types()
    if not result:
        return []
    summary = []
    for event in result.get("collection", []):
        if not event.get("active", True):
            continue
        summary.append({
            "name": event.get("name", "Unknown"),
            "duration_minutes": event.get("duration", 0),
            "description": (event.get("description_plain") or "").strip() or None,
            "color": event.get("color"),
            "scheduling_url": event.get("scheduling_url"),
        })
    return summary


def get_event_type_uri(event_name: str) -> str | None:
    data = get_event_types()
    if not data:
        return None
    for event in data.get("collection", []):
        if event.get("name", "").lower() == event_name.lower():
            return event.get("uri")
    return None


def get_event_type_details(event_name: str) -> dict | None:
    """Returns full event type object by name (case-insensitive)."""
    data = get_event_types()
    if not data:
        return None
    for event in data.get("collection", []):
        if event.get("name", "").lower() == event_name.lower():
            return event
    return None


# ─── Available Slots ─────────────────────────────────────────────────────────

def get_available_slots(event_name: str, date_str: str) -> dict:
    """
    Fetch available time slots from Calendly for a given event type and date.

    Args:
        event_name: The event type name (e.g. "30 Minute Meeting")
        date_str:   Date in YYYY-MM-DD format (IST date)

    Returns:
        {
          "slots": ["10:00 AM", "10:30 AM", ...],   # IST formatted
          "raw_slots": ["2026-06-06T04:30:00.000000Z", ...],  # UTC start times
          "error": None | "no_slots" | "api_error" | "invalid_event"
        }
    """
    event_type_uri = get_event_type_uri(event_name)
    if not event_type_uri:
        return {"slots": [], "raw_slots": [], "error": "invalid_event"}

    # Build IST midnight → 23:59 for the requested date, convert to UTC
    try:
        ist_start = datetime(
            *[int(x) for x in date_str.split("-")],
            0, 0, 0,
            tzinfo=IST
        )
    except Exception:
        return {"slots": [], "raw_slots": [], "error": "invalid_date"}

    ist_end = ist_start.replace(hour=23, minute=59, second=59)

    # Convert to UTC ISO-8601 strings required by Calendly
    utc_start = ist_start.astimezone(ZoneInfo("UTC")).strftime("%Y-%m-%dT%H:%M:%SZ")
    utc_end = ist_end.astimezone(ZoneInfo("UTC")).strftime("%Y-%m-%dT%H:%M:%SZ")

    data = _make_calendly_request(
        "GET", 
        "event_type_available_times",
        params={
            "event_type": event_type_uri,
            "start_time": utc_start,
            "end_time": utc_end
        }
    )

    if not data:
        return {"slots": [], "raw_slots": [], "error": "api_error"}

    available_times = data.get("collection", [])
    if not available_times:
        return {"slots": [], "raw_slots": [], "error": "no_slots"}

    raw_slots = []
    formatted_slots = []

    for item in available_times:
        start_utc_str = item.get("start_time", "")
        if not start_utc_str:
            continue
        try:
            # Parse UTC → convert to IST
            dt_utc = datetime.fromisoformat(
                start_utc_str.replace("Z", "+00:00")
            )
            dt_ist = dt_utc.astimezone(IST)
            raw_slots.append(start_utc_str)
            formatted_slots.append(dt_ist.strftime("%I:%M %p"))  # e.g. "10:00 AM"
        except Exception:
            continue

    if not formatted_slots:
        return {"slots": [], "raw_slots": [], "error": "no_slots"}

    return {"slots": formatted_slots, "raw_slots": raw_slots, "error": None}


def get_available_slots_range(event_name: str, start_date_str: str, days_count: int = 7) -> dict:
    """
    Fetch available time slots from Calendly for a given event type across a range of days (starting from start_date_str).
    Returns:
        {
          "availability": {"2026-06-08": ["10:00 AM", ...], ...},
          "error": None | "api_error" | "invalid_event" | "invalid_date"
        }
    """
    event_type_uri = get_event_type_uri(event_name)
    if not event_type_uri:
        return {"availability": {}, "error": "invalid_event"}

    # Build IST start and end range
    try:
        ist_start = datetime(
            *[int(x) for x in start_date_str.split("-")],
            0, 0, 0,
            tzinfo=IST
        )
    except Exception:
        return {"availability": {}, "error": "invalid_date"}

    ist_end = ist_start + timedelta(days=days_count - 1)
    ist_end = ist_end.replace(hour=23, minute=59, second=59)

    # Convert to UTC ISO-8601 strings
    utc_start = ist_start.astimezone(ZoneInfo("UTC")).strftime("%Y-%m-%dT%H:%M:%SZ")
    utc_end = ist_end.astimezone(ZoneInfo("UTC")).strftime("%Y-%m-%dT%H:%M:%SZ")

    data = _make_calendly_request(
        "GET",
        "event_type_available_times",
        params={
            "event_type": event_type_uri,
            "start_time": utc_start,
            "end_time": utc_end
        }
    )

    if not data:
        return {"availability": {}, "error": "api_error"}

    available_times = data.get("collection", [])
    grouped = {}

    for item in available_times:
        start_utc_str = item.get("start_time", "")
        if not start_utc_str:
            continue
        try:
            dt_utc = datetime.fromisoformat(start_utc_str.replace("Z", "+00:00"))
            dt_ist = dt_utc.astimezone(IST)
            date_key = dt_ist.strftime("%Y-%m-%d")
            time_display = dt_ist.strftime("%I:%M %p")
            
            if date_key not in grouped:
                grouped[date_key] = []
            grouped[date_key].append(time_display)
        except Exception:
            continue

    return {"availability": grouped, "error": None}


def get_raw_slot_time(raw_slots: list[str], selected_display: str) -> str | None:
    """
    Given the list of raw UTC slot strings and a display time (e.g. "10:00 AM"),
    return the matching raw UTC start_time string.
    """
    for raw in raw_slots:
        try:
            dt_utc = datetime.fromisoformat(raw.replace("Z", "+00:00"))
            dt_ist = dt_utc.astimezone(IST)
            if dt_ist.strftime("%I:%M %p") == selected_display:
                return raw
        except Exception:
            continue
    return None


# ─── Scheduling Link (Booking Creation) ──────────────────────────────────────

def create_scheduling_link(event_type_uri: str) -> dict:
    """
    Create a single-use Calendly scheduling link for a given event type.

    Returns:
        {
          "booking_url": "https://calendly.com/...",
          "error": None | "api_error"
        }
    """
    data = _make_calendly_request(
        "POST",
        "scheduling_links",
        json={
            "max_event_count": 1,
            "owner": event_type_uri,
            "owner_type": "EventType"
        }
    )

    if not data:
        return {"booking_url": None, "error": "api_error"}

    booking_url = (
        data.get("resource", {}).get("booking_url")
        or data.get("resource", {}).get("url")
    )

    if not booking_url:
        return {"booking_url": None, "error": "api_error"}

    return {"booking_url": booking_url, "error": None}
