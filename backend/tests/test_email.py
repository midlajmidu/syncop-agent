import pytest
import mongomock
from unittest.mock import patch, MagicMock
from bson import ObjectId

from services.intent_service import detect_intent
from services.email_agent import (
    initial_email_draft,
    process_email_flow,
    detect_email_confirmation,
    detect_email_cancellation,
    extract_email_intent_llm,
    retrieve_email_context,
    generate_email_draft,
    classify_email_sub_intent,
)
from services.chat_service import chat
from services.conversation_service import create_conversation, get_conversation, update_email_state


mock_db = mongomock.MongoClient().db

MOCK_EXTRACTION_WITH_TOPIC = {
    "recipient": ["john@example.com"],
    "cc": [],
    "bcc": [],
    "topic": "pricing plans",
    "intent": "send",
    "email_type": "informational",
    "knowledge_request": "pricing plans and pricing information",
    "references_previous_answer": False,
    "subject_override": None,
    "body_override": None,
    "add_cc": [],
    "add_bcc": [],
    "remove_recipient": None,
}

MOCK_EXTRACTION_RECIPIENT_ONLY = {
    "recipient": ["john@gmail.com"],
    "cc": [],
    "bcc": [],
    "topic": "",
    "intent": "send",
    "email_type": "",
    "knowledge_request": "",
    "references_previous_answer": False,
    "subject_override": None,
    "body_override": None,
    "add_cc": [],
    "add_bcc": [],
    "remove_recipient": None,
}

MOCK_DRAFT = {
    "subject": "Pricing Information",
    "body": "Hello John,\n\nPlease find our pricing details below.\n\nBest regards",
}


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


class TestEmailIntent:
    def test_detects_email_send(self):
        assert detect_intent("Send an email") == "email_send"
        assert detect_intent("Email our refund policy to customer@gmail.com") == "email_send"
        assert detect_intent("Send our pricing to john@example.com") == "email_send"

    def test_detects_email_cancel(self):
        assert detect_intent("cancel email") == "email_cancel"

    def test_email_confirm_when_active(self):
        assert detect_intent("yes", email_active=True) == "email_confirm"
        assert detect_intent("send it", email_active=True) == "email_confirm"

    def test_email_modify_when_active(self):
        assert detect_intent("change subject to Updated Proposal", email_active=True) == "email_modify"


class TestEmailConfirmation:
    def test_detects_yes(self):
        assert detect_email_confirmation("yes") is True
        assert detect_email_confirmation("send it") is True

    def test_detects_no(self):
        assert detect_email_confirmation("no") is False

    def test_detects_cancellation(self):
        assert detect_email_cancellation("cancel email") is True


class TestRagEmailFlow:
    @patch("services.email_agent.generate_email_draft")
    @patch("services.email_agent.retrieve_email_context")
    @patch("services.email_agent.extract_email_intent_llm")
    def test_pricing_email_auto_generates_draft(self, mock_extract, mock_rag, mock_draft, user_id):
        mock_extract.return_value = MOCK_EXTRACTION_WITH_TOPIC
        mock_rag.return_value = ("Our pricing starts at $99/month.", ["document_chunk_0"])
        mock_draft.return_value = MOCK_DRAFT

        conv_id = create_conversation(user_id)
        update_email_state(conv_id, True, "drafting", initial_email_draft())
        conversation = get_conversation(conv_id)

        response = process_email_flow(
            conv_id,
            "Send an email to john@example.com about our pricing plans",
            conversation,
            user_id=user_id,
        )

        assert "john@example.com" in response
        assert "Pricing Information" in response
        assert "Would you like me to send" in response
        mock_rag.assert_called_once()
        mock_draft.assert_called_once()
        conv = get_conversation(conv_id)
        assert conv["email_data"]["awaiting_confirmation"] is True

    @patch("services.email_agent.extract_email_intent_llm")
    def test_recipient_only_asks_for_topic(self, mock_extract, user_id):
        mock_extract.return_value = MOCK_EXTRACTION_RECIPIENT_ONLY

        conv_id = create_conversation(user_id)
        update_email_state(conv_id, True, "drafting", initial_email_draft())
        conversation = get_conversation(conv_id)

        response = process_email_flow(
            conv_id,
            "Send an email to john@gmail.com",
            conversation,
            user_id=user_id,
        )

        assert "what would you like the email to be about" in response.lower()
        mock_extract.assert_called_once()

    @patch("services.email_agent.send_email")
    @patch("services.email_agent.generate_email_draft")
    @patch("services.email_agent.retrieve_email_context")
    @patch("services.email_agent.extract_email_intent_llm")
    def test_confirmation_sends_email(self, mock_extract, mock_rag, mock_draft, mock_send, user_id):
        mock_extract.return_value = {"recipient": [], "cc": [], "bcc": [], "topic": "", "intent": "confirm",
                                     "knowledge_request": "", "references_previous_answer": False,
                                     "subject_override": None, "body_override": None, "add_cc": [], "add_bcc": [],
                                     "remove_recipient": None, "email_type": ""}
        mock_send.return_value = {"success": True, "to": ["john@example.com"], "subject": "Pricing Information"}

        conv_id = create_conversation(user_id)
        draft = initial_email_draft()
        draft.update({
            "to": ["john@example.com"],
            "subject": "Pricing Information",
            "body": "Hello John,\n\nPricing details here.\n\nBest regards",
            "awaiting_confirmation": True,
        })
        update_email_state(conv_id, True, "draft_ready", draft)
        conversation = get_conversation(conv_id)

        response = process_email_flow(conv_id, "yes", conversation, user_id=user_id)

        assert "sent successfully" in response.lower()
        mock_send.assert_called_once()

    @patch("services.email_agent.generate_email_draft")
    @patch("services.email_agent.retrieve_email_context")
    @patch("services.email_agent.extract_email_intent_llm")
    def test_send_that_uses_previous_context(self, mock_extract, mock_rag, mock_draft, user_id):
        mock_extract.return_value = {
            "recipient": ["john@gmail.com"],
            "cc": [], "bcc": [],
            "topic": "",
            "intent": "send",
            "email_type": "informational",
            "knowledge_request": "",
            "references_previous_answer": True,
            "subject_override": None, "body_override": None,
            "add_cc": [], "add_bcc": [], "remove_recipient": None,
        }
        mock_rag.return_value = ("We offer consulting, onboarding, and support.", ["conversation_history"])
        mock_draft.return_value = {
            "subject": "Our Services Overview",
            "body": "Hello,\n\nWe offer consulting, onboarding, and support.\n\nBest regards",
        }

        conv_id = create_conversation(user_id)
        update_email_state(conv_id, True, "drafting", initial_email_draft())
        conversation = get_conversation(conv_id)
        history = [
            {"role": "user", "content": "What services do you offer?"},
            {"role": "assistant", "content": "We offer consulting, onboarding, and support services."},
        ]

        response = process_email_flow(
            conv_id,
            "Send that to john@gmail.com",
            conversation,
            history=history,
            user_id=user_id,
        )

        assert "john@gmail.com" in response
        assert "Would you like me to send" in response
        mock_rag.assert_called_once()
        _, kwargs = mock_rag.call_args
        assert kwargs.get("use_previous_answer") is True


class TestEmailSMTP:
    @patch("tools.email.smtplib.SMTP_SSL")
    def test_send_email_success(self, mock_smtp):
        from tools.email import send_email

        server = MagicMock()
        mock_smtp.return_value.__enter__.return_value = server

        with patch("tools.email.settings.EMAIL_ADDRESS", "test@gmail.com"), patch(
            "tools.email.settings.EMAIL_APP_PASSWORD", "abcd efgh ijkl mnop"
        ):
            result = send_email(
                to=["john@example.com"],
                subject="Hello",
                body="Test message",
                cc=["manager@example.com"],
            )

        assert result["success"] is True
        server.login.assert_called_once()
        server.sendmail.assert_called_once()

    @patch("tools.email.smtplib.SMTP_SSL")
    def test_send_email_failure(self, mock_smtp):
        from tools.email import send_email

        mock_smtp.return_value.__enter__.side_effect = Exception("connection refused")

        with patch("tools.email.settings.EMAIL_ADDRESS", "test@gmail.com"), patch(
            "tools.email.settings.EMAIL_APP_PASSWORD", "abcd efgh ijkl mnop"
        ):
            result = send_email(
                to=["john@example.com"],
                subject="Hello",
                body="Test message",
            )

        assert result["success"] is False


class TestEmailChatIntegration:
    @patch("services.chat_service.process_email_flow")
    def test_chat_routes_send_email_intent(self, mock_flow, user_id):
        mock_flow.return_value = "What would you like the email to be about?"
        conv_id = create_conversation(user_id)

        result = chat(conv_id, "Send an email", user_id)

        assert "email" in result["answer"].lower()
        mock_flow.assert_called_once()
        conv = get_conversation(conv_id)
        assert conv["email_active"] is True
