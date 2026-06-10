import pytest
import mongomock
from unittest.mock import patch
from bson import ObjectId

from services.conversation_service import create_conversation, get_conversation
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
    mock_db.users.insert_one({"_id": uid, "email": "test@example.com"})
    return str(uid)


class TestWeatherChatRouting:
    @patch("services.chat_service._invoke_graph")
    def test_weather_question_routes_to_weather_not_documents(self, mock_invoke, user_id, capsys):
        conv_id = create_conversation(user_id)
        mock_invoke.return_value = {
            "route": "weather",
            "answer": "It is 30°C and sunny in Kochi.",
        }

        result = chat(conv_id, "What's the weather today?", user_id)

        assert "30°C" in result["answer"] or "sunny" in result["answer"].lower()
        mock_invoke.assert_called_once()
        _args, kwargs = mock_invoke.call_args
        assert kwargs["intent"] == "weather"
        assert kwargs["route_label"] == "weather"

        captured = capsys.readouterr().out
        assert "QUESTION: What's the weather today?" in captured
        assert "DETECTED_INTENT: weather" in captured
        _args, kwargs = mock_invoke.call_args
        assert kwargs["route_label"] == "weather"
        assert kwargs["intent"] == "weather"

    @patch("services.chat_service._invoke_graph")
    def test_weather_during_booking_suspends_booking(self, mock_invoke, user_id):
        conv_id = create_conversation(user_id)
        mock_db.conversations.update_one(
            {"_id": ObjectId(conv_id)},
            {
                "$set": {
                    "booking_active": True,
                    "booking_step": "selecting_slot",
                    "booking_data": {"event_type": "30 Minute Meeting"},
                }
            },
        )
        mock_invoke.return_value = {
            "route": "weather",
            "answer": "It may rain tomorrow in Kochi with an 80% chance.",
        }

        result = chat(conv_id, "Will it rain tomorrow in Kochi?", user_id)

        assert "rain" in result["answer"].lower() or "Kochi" in result["answer"]
        conv = get_conversation(conv_id)
        assert conv["booking_active"] is False
        assert conv["suspended_booking"] is not None
