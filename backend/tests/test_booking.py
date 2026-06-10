import pytest
from unittest.mock import patch

from services.booking_agent import (
    detect_confirmation,
    extract_booking_entities,
    merge_booking_state,
    resolve_slot_selection,
)
from services.option_resolver import parse_option_index, resolve_resume_booking_choice


class TestDetectConfirmation:
    @patch("services.booking_agent._llm")
    def test_detects_yes(self, mock_llm):
        mock_llm.return_value = "yes"
        assert detect_confirmation("Yes, go ahead") is True

    @patch("services.booking_agent._llm")
    def test_detects_no(self, mock_llm):
        mock_llm.return_value = "no"
        assert detect_confirmation("Nope, cancel") is False

    @patch("services.booking_agent._llm")
    def test_uses_llm_for_ambiguous(self, mock_llm):
        mock_llm.return_value = "null"
        assert detect_confirmation("maybe") is None


class TestExtractBookingEntities:
    @patch("services.booking_agent._llm")
    def test_extracts_valid_email(self, mock_llm):
        mock_llm.return_value = (
            '{"event_type": null, "date": null, "time": null, "time_period": null, '
            '"duration": null, "name": "Midlaj", "email": "midlaj@example.com"}'
        )
        result = extract_booking_entities("midlaj@example.com", ["30 Minute Meeting"])
        assert result["email"] == "midlaj@example.com"

    @patch("services.booking_agent._llm")
    def test_rejects_invalid_email(self, mock_llm):
        mock_llm.return_value = (
            '{"event_type": null, "date": null, "time": null, "time_period": null, '
            '"duration": null, "name": null, "email": "not-an-email"}'
        )
        result = extract_booking_entities("not-an-email", ["30 Minute Meeting"])
        assert result["email"] is None

    @patch("services.booking_agent._llm")
    def test_returns_all_null_when_llm_fails(self, mock_llm):
        mock_llm.return_value = "not json"
        result = extract_booking_entities("hello", ["30 Minute Meeting"])
        assert result["event_type"] is None
        assert result["email"] is None


class TestMergeBookingState:
    def test_does_not_overwrite_with_none(self):
        existing = {"name": "Midlaj", "email": None}
        merged = merge_booking_state(existing, {"name": None, "email": "a@b.com"})
        assert merged["name"] == "Midlaj"
        assert merged["email"] == "a@b.com"

    def test_ignores_empty_string(self):
        existing = {"name": "Midlaj"}
        merged = merge_booking_state(existing, {"name": ""})
        assert merged["name"] == "Midlaj"

    def test_overwrites_with_new_value(self):
        existing = {"name": "Old"}
        merged = merge_booking_state(existing, {"name": "New"})
        assert merged["name"] == "New"


class TestResolveSlotSelection:
    def test_returns_none_when_no_slots(self):
        assert resolve_slot_selection("1", []) is None

    def test_resolves_by_numeric_fallback(self):
        slots = ["09:00 AM", "09:30 AM", "10:00 AM"]
        assert resolve_slot_selection("3", slots) == "10:00 AM"
        assert resolve_slot_selection("option 2", slots) == "09:30 AM"

    @patch("services.booking_agent._llm")
    def test_llm_result_verified_against_slots(self, mock_llm):
        mock_llm.return_value = "10:00 AM"
        slots = ["09:00 AM", "10:00 AM"]
        assert resolve_slot_selection("around ten", slots) == "10:00 AM"


class TestResumeChoice:
    def test_numeric_resume_choices(self):
        assert resolve_resume_booking_choice("1") == "continue"
        assert resolve_resume_booking_choice("2") == "new"
        assert resolve_resume_booking_choice("option 1") == "continue"

    def test_phrase_resume_choices(self):
        assert resolve_resume_booking_choice("continue booking") == "continue"
        assert resolve_resume_booking_choice("start new booking") == "new"


class TestOptionResolver:
    def test_parse_option_index(self):
        assert parse_option_index("option 3", 5) == 3
        assert parse_option_index("third", 5) == 3
