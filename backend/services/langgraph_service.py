"""
LangGraph routing for document Q&A, tools, and booking activation.
"""
import json
from typing import TypedDict

from langgraph.graph import END, StateGraph

from services.intent_service import WEATHER_RE, detect_intent
from services.llm_service import (
    generate_answer,
    generate_qa_response,
    generate_tool_response,
)
from services.qa_service import find_qa_answer
from services.retriever_service import retrieve_context
from tools.datetime_tool import get_current_datetime
from tools.weather import get_weather_for_question, resolve_weather_location


class GraphState(TypedDict):
    question: str
    user_id: str
    history: list
    route: str
    answer: str


def _log_tool_route(question: str, intent: str, route: str, tool_name: str | None = None) -> None:
    print("QUESTION:", question)
    print("DETECTED_INTENT:", intent)
    print("SELECTED_ROUTE:", route)
    print("TOOL_CALLED:", tool_name or "none")


def _router_node(state: GraphState) -> GraphState:
    question = state["question"]
    intent = detect_intent(question, booking_active=False)

    # Safety net: weather keywords must never fall through to document retrieval.
    if intent in {"general_query", "document_query"} and WEATHER_RE.search(question):
        intent = "weather"

    route_map = {
        "document_query": "knowledge",
        "general_query": "knowledge",
        "qa": "knowledge",
        "weather": "weather",
        "datetime": "datetime",
        "booking_start": "booking",
        "booking_continue": "booking",
        "booking": "booking",
        "unsupported": "knowledge",
    }
    route = route_map.get(intent, "knowledge")
    _log_tool_route(question, intent, route)
    return {**state, "route": route}


def _knowledge_node(state: GraphState) -> GraphState:
    question = state["question"]
    history = state.get("history") or []
    user_id = state.get("user_id")

    qa_answer = find_qa_answer(question)
    if qa_answer:
        answer = generate_qa_response(question, qa_answer, history=history, user_id=user_id)
        return {**state, "answer": answer}

    contexts = retrieve_context(question, user_id or "")
    if contexts:
        context_text = "\n\n".join(item["content"] for item in contexts if item.get("content"))
    else:
        context_text = ""

    answer = generate_answer(question, context_text, history=history, user_id=user_id)
    return {**state, "answer": answer}


def _weather_node(state: GraphState) -> GraphState:
    question = state["question"]
    city = resolve_weather_location(question)
    _log_tool_route(question, "weather", "weather", "get_weather_for_question")

    weather = get_weather_for_question(question)
    tool_result = json.dumps(weather)
    answer = generate_tool_response(
        question,
        tool_result,
        history=state.get("history"),
        user_id=state.get("user_id"),
    )
    return {**state, "answer": answer, "route": "weather"}


def _datetime_node(state: GraphState) -> GraphState:
    _log_tool_route(state["question"], "datetime", "datetime", "get_current_datetime")
    tool_result = json.dumps(get_current_datetime())
    answer = generate_tool_response(
        state["question"],
        tool_result,
        history=state.get("history"),
        user_id=state.get("user_id"),
    )
    return {**state, "answer": answer, "route": "datetime"}


def _booking_node(state: GraphState) -> GraphState:
    return {**state, "route": "booking", "answer": ""}


def _route_selector(state: GraphState) -> str:
    return state.get("route") or "knowledge"


def _build_graph():
    workflow = StateGraph(GraphState)
    workflow.add_node("router", _router_node)
    workflow.add_node("knowledge", _knowledge_node)
    workflow.add_node("weather", _weather_node)
    workflow.add_node("datetime", _datetime_node)
    workflow.add_node("booking", _booking_node)

    workflow.set_entry_point("router")
    workflow.add_conditional_edges(
        "router",
        _route_selector,
        {
            "knowledge": "knowledge",
            "weather": "weather",
            "datetime": "datetime",
            "booking": "booking",
        },
    )
    workflow.add_edge("knowledge", END)
    workflow.add_edge("weather", END)
    workflow.add_edge("datetime", END)
    workflow.add_edge("booking", END)
    return workflow.compile()


graph = _build_graph()
