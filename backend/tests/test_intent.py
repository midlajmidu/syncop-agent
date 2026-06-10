import pytest
from unittest.mock import patch

from services.intent_service import detect_intent


class TestDetectIntent:
    def test_detects_greeting(self):
        assert detect_intent("Hi") == "greeting"
        assert detect_intent("Good morning") == "greeting"

    def test_detects_identity(self):
        assert detect_intent("Who are you?") == "identity"

    def test_detects_human_handoff(self):
        assert detect_intent("Can I talk to a human?") == "human_handoff"

    def test_detects_document_query(self):
        assert detect_intent("Who is Midlaj?") == "document_query"
        assert detect_intent("What services do you offer?") == "document_query"

    def test_detects_booking_start(self):
        assert detect_intent("Book a meeting") == "booking_start"

    def test_detects_booking_continue(self):
        assert detect_intent("continue booking") == "booking_continue"

    def test_detects_weather_intent(self):
        assert detect_intent("What's the weather today?") == "weather"
        assert detect_intent("Weather in Kochi") == "weather"
        assert detect_intent("Will it rain tomorrow?") == "weather"
        assert detect_intent("Current weather") == "weather"
        assert detect_intent("Weather forecast") == "weather"

    def test_detects_booking_reply_with_pending_slot_question(self):
        pending = {
            "type": "slot_selection",
            "options": ["09:00 AM", "09:30 AM", "10:00 AM"],
        }
        assert detect_intent("option 3", booking_active=True, pending_question=pending) == "booking_reply"

    def test_document_query_wins_over_active_booking(self):
        assert detect_intent("Who is Midlaj?", booking_active=True) == "document_query"

    @patch("services.intent_service.chat")
    def test_defaults_to_knowledge_on_unknown(self, mock_chat):
        mock_chat.return_value = "general_query"
        assert detect_intent("xyzzy plugh") == "general_query"

    @patch("services.intent_service.chat")
    def test_strips_think_tags(self, mock_chat):
        mock_chat.return_value = "document_query"
        assert detect_intent("tell me something obscure") == "document_query"
