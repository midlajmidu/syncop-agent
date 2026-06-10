import pytest
from unittest.mock import patch, MagicMock
from datetime import datetime
from zoneinfo import ZoneInfo

IST = ZoneInfo("Asia/Kolkata")

# ─── Test Confirmation & Cancellation Detection ──────────────────────────────

@patch("services.booking_agent._llm")
def test_detect_confirmation(mock_llm):
    from services.booking_agent import detect_confirmation
    
    mock_llm.return_value = "yes"
    assert detect_confirmation("Yes, go ahead") is True
    assert detect_confirmation("sure") is True
    
    mock_llm.return_value = "no"
    assert detect_confirmation("Nope, cancel") is False
    assert detect_confirmation("yesterday was cloudy") is False
    
    mock_llm.return_value = "null"
    assert detect_confirmation("maybe") is None


@patch("services.booking_agent._llm")
def test_detect_cancellation(mock_llm):
    from services.booking_agent import detect_cancellation
    
    mock_llm.return_value = "yes"
    assert detect_cancellation("cancel booking") is True
    assert detect_cancellation("stop please") is True
    assert detect_cancellation("I do not want to schedule anymore") is True
    
    mock_llm.return_value = "no"
    assert detect_cancellation("I want to continue") is False


# ─── Test LLM Date Normalization Fallback ────────────────────────────────────

@patch("services.ollama_service.chat")
def test_normalize_date_llm_fallback(mock_chat):
    from services.datetime_parser import normalize_date
    mock_chat.return_value = "2026-06-30"
    
    res = normalize_date("three weeks from now")
    assert res == "2026-06-30"


# ─── Test LangGraph Fallback Routing ─────────────────────────────────────────

@patch("services.langgraph_service.find_qa_answer")
@patch("services.langgraph_service.retrieve_context")
@patch("services.langgraph_service.generate_answer")
def test_langgraph_qa_fallback_to_knowledge(mock_gen, mock_ret, mock_qa):
    from services.langgraph_service import graph
    
    # Mock QA not found
    mock_qa.return_value = None
    
    # Mock RAG retrieval and generation
    mock_ret.return_value = [{"content": "Custom doc content"}]
    mock_gen.return_value = "Answer generated from RAG documents."
    
    # Invoke the graph with router forcing 'qa' intent first
    with patch("services.langgraph_service.detect_intent", return_value="qa"):
        result = graph.invoke({
            "question": "What is the tuition fee?",
            "user_id": "test_user",
            "route": "",
            "answer": ""
        })
        
        # Verify it fell back to RAG successfully
        assert result["answer"] == "Answer generated from RAG documents."
        mock_ret.assert_called_once()
        mock_gen.assert_called_once()


# ─── Test Conversational Availability inside Booking Flow ─────────────────────

@patch("services.chat_service.set_pending_question")
@patch("services.chat_service.get_event_type_names")
@patch("services.chat_service.get_available_slots")
@patch("services.chat_service._llm")
@patch("services.chat_service.update_booking_state")
@patch("services.chat_service.update_booking_data")
@patch("services.chat_service.update_booking_step")
@patch("services.chat_service.detect_cancellation")
@patch("services.chat_service.detect_confirmation")
def test_process_booking_flow_asks_slots(mock_conf, mock_cancel, mock_step, mock_data, mock_state, mock_llm, mock_slots, mock_names, mock_pending):
    from services.chat_service import process_booking_flow
    
    mock_cancel.return_value = False
    mock_conf.return_value = None
    mock_names.return_value = ["30 Minute Meeting"]
    mock_slots.return_value = {
        "slots": ["10:00 AM", "11:00 AM"],
        "raw_slots": ["2026-06-15T04:30:00Z", "2026-06-15T05:30:00Z"],
        "error": None
    }
    mock_llm.return_value = "Here are the available slots for Monday: 10:00 AM and 11:00 AM."

    conversation = {
        "booking_active": True,
        "booking_step": "selecting_event_type",
        "booking_data": {
            "event_type": "30 Minute Meeting",
            "event_type_uri": "uri123"
        }
    }
    
    with patch("services.chat_service.detect_intent", return_value="calendar"):
        with patch("services.chat_service.extract_booking_entities") as mock_extract:
            mock_extract.return_value = {
                "event_type": None,
                "date": "2026-06-15",
                "time": None,
                "name": None,
                "email": None
            }
            
            res = process_booking_flow("conv_id", "what times are available next Monday?", conversation)
            
            assert "10:00 AM" in res or "Monday" in res
            mock_slots.assert_called_once_with("30 Minute Meeting", "2026-06-15")
            mock_data.assert_called()
            mock_step.assert_any_call("conv_id", "selecting_slot")


@patch("services.booking_agent._llm")
def test_filter_slots_by_period(mock_llm):
    from services.booking_agent import filter_slots_by_period
    
    available = ["09:00 AM", "10:30 AM", "12:00 PM", "01:30 PM", "03:00 PM"]
    
    # Simulate LLM returning a valid JSON list matching "afternoon" slots
    mock_llm.return_value = '["12:00 PM", "01:30 PM", "03:00 PM"]'
    res = filter_slots_by_period("afternoon works", available)
    assert res == ["12:00 PM", "01:30 PM", "03:00 PM"]
    
    # Simulate LLM returning empty or invalid JSON
    mock_llm.return_value = '[]'
    res = filter_slots_by_period("something else", available)
    assert res == []
    
    mock_llm.return_value = 'invalid json response'
    res = filter_slots_by_period("invalid", available)
    assert res == []


