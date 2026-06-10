import pytest
import mongomock
from unittest.mock import patch, MagicMock
from bson import ObjectId

from services.conversation_service import create_conversation, get_conversation
from services.pending_question_service import (
    answers_pending_question,
    build_pending_question,
    resolve_pending_answer,
)
from services.chat_service import chat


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


class TestPendingQuestionSystem:
    def test_resume_booking_numeric_answer(self):
        pending = build_pending_question(
            "resume_booking",
            options=["Continue previous booking", "Start a new booking"],
        )
        assert answers_pending_question("1", pending) is True
        assert resolve_pending_answer("1", pending)["action"] == "continue"

    def test_slot_selection_numeric_answer(self):
        pending = build_pending_question(
            "slot_selection",
            options=["09:00 AM", "09:30 AM", "10:00 AM"],
        )
        assert answers_pending_question("option 3", pending) is True
        assert resolve_pending_answer("option 3", pending)["value"] == "10:00 AM"

    def test_document_question_does_not_answer_name_prompt(self):
        pending = build_pending_question("name_collection")
        assert answers_pending_question("Who is Midlaj?", pending) is False


class TestChatRouting:
    @patch("services.chat_service.graph.invoke")
    @patch("services.chat_service.process_booking_flow")
    def test_document_query_during_booking_suspends_flow(self, mock_booking, mock_graph, user_id):
        conv_id = create_conversation(user_id)
        mock_db.conversations.update_one(
            {"_id": ObjectId(conv_id)},
            {
                "$set": {
                    "booking_active": True,
                    "booking_step": "collecting_name",
                    "booking_data": {"event_type": "30 Minute Meeting", "date": "2026-06-15"},
                    "pending_question": build_pending_question("name_collection"),
                }
            },
        )

        mock_graph.return_value = {"answer": "Midlaj is a team member.", "route": "knowledge"}

        result = chat(conv_id, "Who is Midlaj?", user_id)

        assert result["answer"] == "Midlaj is a team member."
        mock_booking.assert_not_called()
        conv = get_conversation(conv_id)
        assert conv["booking_active"] is False
        assert conv["suspended_booking"] is not None

    @patch("services.chat_service._llm")
    @patch("services.chat_service.process_booking_flow")
    def test_resume_prompt_accepts_numeric_one(self, mock_booking, mock_llm, user_id):
        conv_id = create_conversation(user_id)
        mock_db.conversations.update_one(
            {"_id": ObjectId(conv_id)},
            {
                "$set": {
                    "pending_resume_prompt": True,
                    "pending_question": build_pending_question(
                        "resume_booking",
                        options=["Continue previous booking", "Start a new booking"],
                    ),
                    "suspended_booking": {
                        "booking_step": "selecting_slot",
                        "booking_data": {"event_type": "30 Minute Meeting", "date": "2026-06-15"},
                    },
                }
            },
        )
        mock_booking.return_value = "Great, let's continue your booking."

        result = chat(conv_id, "1", user_id)

        assert "continue" in result["answer"].lower() or result["answer"] == "Great, let's continue your booking."
        mock_booking.assert_called_once()

    @patch("services.llm_service.chat")
    def test_greeting_does_not_hit_documents(self, mock_chat, user_id):
        mock_chat.return_value = "Hello! I'm the SyncOps Assistant."
        conv_id = create_conversation(user_id)

        result = chat(conv_id, "Hi", user_id)

        assert "SyncOps" in result["answer"] or "hello" in result["answer"].lower()
        conv = get_conversation(conv_id)
        assert conv["booking_active"] is False

    @patch("services.llm_service.chat")
    def test_identity_question(self, mock_chat, user_id):
        mock_chat.return_value = "I'm the SyncOps Assistant."
        conv_id = create_conversation(user_id)

        result = chat(conv_id, "Who are you?", user_id)

        assert "SyncOps" in result["answer"]

    @patch("services.llm_service.chat")
    def test_human_handoff_response(self, mock_chat, user_id):
        mock_chat.return_value = (
            "I cannot directly transfer you to a human representative, "
            "but I can continue assisting using the available knowledge base and booking services."
        )
        conv_id = create_conversation(user_id)

        result = chat(conv_id, "Can I talk to a human?", user_id)

        assert "human" in result["answer"].lower()

    @patch("services.chat_service.graph.invoke")
    def test_services_question_routes_to_documents(self, mock_graph, user_id):
        conv_id = create_conversation(user_id)
        mock_graph.return_value = {
            "answer": "We offer consulting, onboarding, and support services.",
            "route": "knowledge",
        }

        result = chat(conv_id, "What services do you offer?", user_id)

        assert "services" in result["answer"].lower()
        mock_graph.assert_called_once()
