import pytest
import mongomock
from unittest.mock import patch, MagicMock
from bson import ObjectId

from services.conversation_service import create_conversation, get_conversation
from services.conversation_state import (
    get_missing_booking_fields,
    is_availability_query,
    is_continuation_message,
)
from services.intent_service import detect_intent
from services.chat_service import process_booking_flow
from services.pending_question_service import build_pending_question


mock_db = mongomock.MongoClient().db


@pytest.fixture(autouse=True)
def patch_db():
    for col in mock_db.list_collection_names():
        mock_db[col].drop()
    with patch("database.mongodb.db", mock_db), patch("services.conversation_service.db", mock_db):
        yield


@pytest.fixture
def user_id():
    uid = ObjectId()
    mock_db.users.insert_one({"_id": uid, "email": "test@example.com", "name": "Test User"})
    return str(uid)


class TestConversationStateHelpers:
    def test_missing_fields_only_time(self):
        data = {
            "event_type": "midlaj personal",
            "date": "2026-06-11",
            "name": "Keerthana",
            "email": "keerthanap0310@gmail.com",
        }
        assert get_missing_booking_fields(data) == ["time"]

    def test_continuation_messages(self):
        assert is_continuation_message("continue booking") is True
        assert is_continuation_message("Tomorrow") is False

    def test_availability_query(self):
        assert is_availability_query("What timings are available?") is True
        assert is_availability_query("Who is Midlaj?") is False


class TestIntentPriority:
    def test_document_query_wins_over_pending_name_question(self):
        pending = build_pending_question("name_collection")
        assert detect_intent("Who is Midlaj?", booking_active=True, pending_question=pending) == "document_query"

    def test_calendar_during_active_booking(self):
        assert detect_intent("What timings are available?", booking_active=True) == "calendar"

    def test_greeting_wins_over_pending_question(self):
        pending = build_pending_question("email_collection")
        assert detect_intent("hello", booking_active=True, pending_question=pending) == "greeting"


class TestBookingMemory:
    @patch("services.chat_service.detect_cancellation", return_value=False)
    @patch("services.chat_service.extract_booking_entities", return_value={})
    @patch("services.chat_service.get_available_slots")
    @patch("services.chat_service.get_event_type_names")
    @patch("services.chat_service._llm")
    def test_availability_uses_stored_date(self, mock_llm, mock_event_types, mock_slots, _mock_extract, _mock_cancel, user_id):
        mock_event_types.return_value = ["midlaj personal", "30 Minute Meeting"]
        mock_slots.return_value = {
            "slots": ["09:00 AM", "10:00 AM"],
            "raw_slots": ["2026-06-11T09:00:00+05:30", "2026-06-11T10:00:00+05:30"],
        }
        mock_llm.return_value = "Here are the available slots."

        conv_id = create_conversation(user_id)
        booking_data = {
            "event_type": "midlaj personal",
            "event_type_uri": "https://calendly.com/test",
            "date": "2026-06-11",
            "time": None,
            "name": None,
            "email": None,
            "available_slots": [],
            "raw_slots": [],
            "slots_date": None,
        }
        mock_db.conversations.update_one(
            {"_id": ObjectId(conv_id)},
            {
                "$set": {
                    "booking_active": True,
                    "booking_step": "collecting_date",
                    "booking_data": booking_data,
                    "pending_question": build_pending_question("date_selection"),
                }
            },
        )

        conversation = get_conversation(conv_id)
        process_booking_flow(conv_id, "What timings are available?", conversation, user_id=user_id)

        mock_slots.assert_called_once_with("midlaj personal", "2026-06-11")
        updated = get_conversation(conv_id)
        assert updated["booking_data"]["date"] == "2026-06-11"
        assert updated["booking_data"]["available_slots"] == ["09:00 AM", "10:00 AM"]

    @patch("services.chat_service.detect_cancellation", return_value=False)
    @patch("services.chat_service.is_past_date", return_value=False)
    @patch("services.chat_service.get_available_slots")
    @patch("services.chat_service.get_event_type_names")
    @patch("services.chat_service.extract_booking_entities")
    def test_continue_booking_skips_entity_extraction(
        self, mock_extract, mock_event_types, mock_slots, _mock_past, _mock_cancel, user_id
    ):
        mock_event_types.return_value = ["midlaj personal", "30 Minute Meeting"]
        mock_extract.return_value = {"event_type": "30 Minute Meeting"}
        mock_slots.return_value = {
            "slots": ["09:00 AM", "10:00 AM"],
            "raw_slots": ["2026-06-11T09:00:00+05:30", "2026-06-11T10:00:00+05:30"],
        }

        conv_id = create_conversation(user_id)
        booking_data = {
            "event_type": "midlaj personal",
            "event_type_uri": "https://calendly.com/personal",
            "date": "2026-06-11",
            "time": None,
            "name": None,
            "email": None,
            "available_slots": [],
            "raw_slots": [],
            "slots_date": None,
        }
        mock_db.conversations.update_one(
            {"_id": ObjectId(conv_id)},
            {
                "$set": {
                    "booking_active": True,
                    "booking_step": "collecting_date",
                    "booking_data": booking_data,
                }
            },
        )

        conversation = get_conversation(conv_id)
        with patch("services.chat_service.generate_slot_prompt", return_value="Pick a time slot."):
            process_booking_flow(conv_id, "continue booking", conversation, user_id=user_id)

        mock_extract.assert_not_called()
        updated = get_conversation(conv_id)
        assert updated["booking_data"]["event_type"] == "midlaj personal"


class TestRagEmailMemory:
    @patch("services.email_agent.send_email")
    @patch("services.email_agent.generate_email_draft")
    @patch("services.email_agent.extract_email_intent_llm")
    def test_send_that_uses_stored_rag_answer(
        self, mock_extract, mock_draft, mock_send, user_id
    ):
        from services.email_agent import process_email_flow

        mock_extract.return_value = {
            "recipient": ["john@gmail.com"],
            "cc": [],
            "bcc": [],
            "topic": "",
            "intent": "send",
            "knowledge_request": "",
            "references_previous_answer": True,
        }
        mock_draft.return_value = {
            "subject": "Our Services",
            "body": "Here is our service overview.",
        }

        conv_id = create_conversation(user_id)
        rag_answer = "We offer AI consulting, RAG systems, and automation."
        mock_db.conversations.update_one(
            {"_id": ObjectId(conv_id)},
            {
                "$set": {
                    "email_active": True,
                    "email_step": "drafting",
                    "email_data": {
                        "to": [],
                        "cc": [],
                        "bcc": [],
                        "subject": "",
                        "body": "",
                        "awaiting_confirmation": False,
                    },
                    "last_rag_answer": rag_answer,
                }
            },
        )

        conversation = get_conversation(conv_id)
        with patch("services.email_agent.retrieve_context") as mock_retrieve:
            process_email_flow(
                conv_id,
                "Send that to john@gmail.com",
                conversation,
                user_id=user_id,
            )
            mock_retrieve.assert_not_called()

        mock_draft.assert_called_once()
        assert mock_draft.call_args[0][1] == rag_answer
