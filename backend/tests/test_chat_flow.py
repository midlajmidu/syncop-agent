import pytest
import mongomock
from unittest.mock import patch, MagicMock
from fastapi.testclient import TestClient
from bson import ObjectId

# Import code to test
from services.conversation_service import get_or_create_conversation
from dependencies.auth import get_current_user
from main import app

# Create a mock database using mongomock
mock_db = mongomock.MongoClient().db

@pytest.fixture(autouse=True)
def patch_db():
    # Clear mongomock collections
    for col in mock_db.list_collection_names():
        mock_db[col].drop()
    # Patch db in the modules
    with patch("database.mongodb.db", mock_db), \
         patch("services.conversation_service.db", mock_db), \
         patch("dependencies.auth.db", mock_db):
        yield

@pytest.fixture
def mock_user():
    # Insert a mock user into mongomock
    user_id = ObjectId("60b9f0f9b1d9c9a7d8e8f8f8")
    user = {"_id": user_id, "email": "test@example.com"}
    mock_db.users.insert_one(user)
    return user

def test_get_or_create_conversation_new(mock_user):
    user_id = str(mock_user["_id"])
    
    # 1. conversation_id is None
    conv_id = get_or_create_conversation(None, user_id)
    assert conv_id is not None
    # Verify it exists in db
    conv = mock_db.conversations.find_one({"_id": ObjectId(conv_id)})
    assert conv is not None
    assert conv["user_id"] == user_id
    assert conv["booking_active"] is False

    # 2. conversation_id is empty string
    conv_id_empty = get_or_create_conversation("", user_id)
    assert conv_id_empty is not None
    assert conv_id_empty != conv_id

    # 3. conversation_id is invalid ObjectId
    conv_id_invalid = get_or_create_conversation("invalid_id", user_id)
    assert conv_id_invalid is not None
    assert conv_id_invalid != conv_id

def test_get_or_create_conversation_existing(mock_user):
    user_id = str(mock_user["_id"])
    
    # Create an existing conversation
    existing_id = get_or_create_conversation(None, user_id)
    
    # Check that retrieving it works
    retrieved_id = get_or_create_conversation(existing_id, user_id)
    assert retrieved_id == existing_id

    # Check that retrieving it with a different user returns a new conversation
    other_user_id = str(ObjectId())
    other_retrieved_id = get_or_create_conversation(existing_id, other_user_id)
    assert other_retrieved_id != existing_id

@patch("services.chat_service.detect_intent")
@patch("services.chat_service.graph.invoke")
def test_chat_endpoint_flow(mock_graph_invoke, mock_detect_intent, mock_user):
    user_id = str(mock_user["_id"])
    client = TestClient(app)
    
    # Override auth dependency
    app.dependency_overrides[get_current_user] = lambda: mock_user
    
    mock_detect_intent.return_value = "general_query"

    # Mock LangGraph response
    mock_graph_invoke.return_value = {
        "question": "hello",
        "user_id": user_id,
        "history": [],
        "route": "general",
        "answer": "Hello! How can I help you today?"
    }

    # Test Case 1: Send message without conversation_id (should auto-create)
    response = client.post(
        "/chat",
        json={"message": "hello"}
    )
    assert response.status_code == 200
    res_data = response.json()
    assert "answer" in res_data
    assert res_data["answer"] == "Hello! How can I help you today?"
    assert "conversation_id" in res_data
    
    conv_id = res_data["conversation_id"]
    assert ObjectId.is_valid(conv_id)

    # Verify conversation title is updated from the first message
    conv = mock_db.conversations.find_one({"_id": ObjectId(conv_id)})
    assert conv["title"] == "hello"
    
    # Verify both user and assistant messages are saved in database
    messages = list(mock_db.messages.find({"conversation_id": conv_id}))
    assert len(messages) == 2
    assert messages[0]["role"] == "user"
    assert messages[0]["content"] == "hello"
    assert messages[1]["role"] == "assistant"
    assert messages[1]["content"] == "Hello! How can I help you today?"

    # Test Case 2: Send message with existing conversation_id (should continue)
    mock_detect_intent.return_value = "general_query"
    mock_graph_invoke.return_value = {
        "question": "how are you?",
        "user_id": user_id,
        "history": messages,
        "route": "general",
        "answer": "I'm doing well, thank you!"
    }
    
    response2 = client.post(
        "/chat",
        json={"message": "how are you?", "conversation_id": conv_id}
    )
    assert response2.status_code == 200
    res_data2 = response2.json()
    assert res_data2["conversation_id"] == conv_id
    assert res_data2["answer"] == "I'm doing well, thank you!"

    # Verify there are now 4 messages in total
    messages_after = list(mock_db.messages.find({"conversation_id": conv_id}))
    assert len(messages_after) == 4
    assert messages_after[2]["role"] == "user"
    assert messages_after[2]["content"] == "how are you?"
    assert messages_after[3]["role"] == "assistant"
    assert messages_after[3]["content"] == "I'm doing well, thank you!"
    
    # Clean up overrides
    app.dependency_overrides.clear()
