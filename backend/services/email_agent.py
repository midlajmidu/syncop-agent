"""
AI-native RAG email agent.

Extracts intent and entities via LLM, retrieves knowledge from RAG,
generates drafts dynamically, and only asks for genuinely missing information.
"""
import json
import re

from logger import logger
from services.booking_agent import _extract_json, _llm
from services.ollama_service import chat
from services.qa_service import find_qa_answer
from services.retriever_service import retrieve_context
from services.pending_question_service import build_pending_question
from tools.email import send_email

EMAIL_CANCEL_RE = re.compile(
    r"\b(cancel email|stop email|abort email|don't send|do not send|never mind|forget (the )?email)\b",
    re.I,
)
EMAIL_CONFIRM_RE = re.compile(
    r"\b(yes|yeah|yep|sure|send|confirm|confirmed|proceed|send it|go ahead|ok|okay|please send|send now)\b",
    re.I,
)
EMAIL_MODIFY_RE = re.compile(
    r"\b(change subject|update subject|edit subject|add cc|add bcc|remove|update (the )?message|"
    r"change (the )?body|make it shorter|make it longer|rewrite)\b",
    re.I,
)


def initial_email_draft() -> dict:
    return {
        "to": [],
        "cc": [],
        "bcc": [],
        "subject": "",
        "body": "",
        "topic": "",
        "knowledge_request": "",
        "email_type": "",
        "rag_context": "",
        "rag_sources": [],
        "awaiting_confirmation": False,
    }


# Backward-compatible alias
def initial_email_data() -> dict:
    return initial_email_draft()


def detect_email_cancellation(message: str) -> bool:
    return bool(EMAIL_CANCEL_RE.search(message))


def detect_email_confirmation(message: str) -> bool | None:
    text = message.lower().strip()
    yes = EMAIL_CONFIRM_RE.search(text)
    no = re.search(r"\b(no|nope|cancel|don't|do not|stop|abort)\b", text)
    if yes and not no:
        return True
    if no and not yes:
        return False
    return None


def classify_email_sub_intent(message: str, draft: dict) -> str:
    """Classify email sub-intent: send, modify, confirm, cancel, or provide_info."""
    if detect_email_cancellation(message):
        return "cancel"
    if draft.get("awaiting_confirmation") and detect_email_confirmation(message) is True:
        return "confirm"
    if draft.get("awaiting_confirmation") and detect_email_confirmation(message) is False:
        return "cancel"
    if draft.get("awaiting_confirmation") and EMAIL_MODIFY_RE.search(message):
        return "modify"
    if draft.get("awaiting_confirmation") and detect_email_confirmation(message) is None:
        if EMAIL_MODIFY_RE.search(message) or "@" in message:
            return "modify"
    if EMAIL_MODIFY_RE.search(message) and draft.get("body"):
        return "modify"
    return "send"


def extract_email_intent_llm(
    message: str,
    history: list[dict],
    current_draft: dict,
    user_id: str | None = None,
) -> dict:
    """LLM-driven entity extraction for email composition."""
    history_block = ""
    if history:
        lines = []
        for msg in history[-8:]:
            role = "User" if msg["role"] == "user" else "Assistant"
            lines.append(f"{role}: {msg['content'][:500]}")
        history_block = "\n".join(lines)

    draft_json = json.dumps(
        {
            "to": current_draft.get("to", []),
            "cc": current_draft.get("cc", []),
            "bcc": current_draft.get("bcc", []),
            "subject": current_draft.get("subject", ""),
            "topic": current_draft.get("topic", ""),
            "knowledge_request": current_draft.get("knowledge_request", ""),
        },
        indent=2,
    )

    prompt = f"""You are an email intent extraction engine for an AI assistant.

Conversation history:
{history_block or "(none)"}

Current email draft state:
{draft_json}

User message:
{message}

Extract email-related information. Return ONLY valid JSON with this schema:
{{
  "recipient": ["email@example.com"],
  "cc": [],
  "bcc": [],
  "topic": "pricing plans",
  "intent": "send",
  "email_type": "informational",
  "knowledge_request": "pricing plans and pricing information",
  "references_previous_answer": false,
  "subject_override": null,
  "body_override": null,
  "add_cc": [],
  "add_bcc": [],
  "remove_recipient": null
}}

Rules:
- recipient: all TO email addresses mentioned (valid email format only).
- cc/bcc: only if explicitly mentioned as CC or BCC.
- topic: what the email is about (e.g. "pricing", "refund policy", "services").
- knowledge_request: the knowledge base search query to retrieve content for the email.
- references_previous_answer: true if user says "that", "this", "the information we discussed", "what you just said", etc.
- intent: one of send, modify, confirm, cancel, provide_info.
- subject_override/body_override: only if user explicitly wants to change subject or body.
- add_cc/add_bcc: new addresses to add when modifying.
- Use null for unknown fields. Use empty arrays when none.
- Do NOT invent email addresses.

Return ONLY JSON. No markdown."""

    raw = chat("email_extract", [{"role": "user", "content": prompt}], user_id=user_id)
    result = _extract_json(raw)
    if not result:
        return {
            "recipient": [],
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
    return result


def _merge_extraction(draft: dict, extracted: dict) -> dict:
    merged = draft.copy()
    if extracted.get("recipient"):
        merged["to"] = list(dict.fromkeys(extracted["recipient"]))
    if extracted.get("cc"):
        merged["cc"] = list(dict.fromkeys(merged.get("cc", []) + extracted["cc"]))
    if extracted.get("bcc"):
        merged["bcc"] = list(dict.fromkeys(merged.get("bcc", []) + extracted["bcc"]))
    if extracted.get("add_cc"):
        merged["cc"] = list(dict.fromkeys(merged.get("cc", []) + extracted["add_cc"]))
    if extracted.get("add_bcc"):
        merged["bcc"] = list(dict.fromkeys(merged.get("bcc", []) + extracted["add_bcc"]))
    if extracted.get("remove_recipient"):
        merged["to"] = [e for e in merged.get("to", []) if e != extracted["remove_recipient"]]
    if extracted.get("topic"):
        merged["topic"] = extracted["topic"]
    if extracted.get("knowledge_request"):
        merged["knowledge_request"] = extracted["knowledge_request"]
    if extracted.get("email_type"):
        merged["email_type"] = extracted["email_type"]
    if extracted.get("subject_override"):
        merged["subject"] = extracted["subject_override"]
    if extracted.get("body_override"):
        merged["body"] = extracted["body_override"]
    return merged


def _get_previous_answer_context(history: list[dict]) -> str:
    for msg in reversed(history):
        if msg["role"] == "assistant" and len(msg.get("content", "")) > 50:
            return msg["content"]
    return ""


def retrieve_email_context(
    query: str,
    user_id: str,
    history: list[dict] | None = None,
    use_previous_answer: bool = False,
    conversation: dict | None = None,
) -> tuple[str, list[str]]:
    """Retrieve RAG context for email generation."""
    if use_previous_answer:
        if conversation and conversation.get("last_rag_answer"):
            answer = conversation["last_rag_answer"]
            logger.info("EMAIL_RAG", extra={"source": "stored_rag_memory", "length": len(answer)})
            return answer, ["stored_rag_memory"]
        if history:
            prev = _get_previous_answer_context(history)
            if prev:
                logger.info("EMAIL_RAG", extra={"source": "previous_answer", "length": len(prev)})
                return prev, ["conversation_history"]

    qa_answer = find_qa_answer(query)
    if qa_answer:
        logger.info("EMAIL_RAG", extra={"source": "qa_pair"})
        return qa_answer, ["qa_pair"]

    contexts = retrieve_context(query, user_id, top_k=5)
    if contexts:
        parts = [c["content"] for c in contexts if c.get("content")]
        combined = "\n\n".join(parts)
        sources = [f"document_chunk_{i}" for i in range(len(parts))]
        logger.info("EMAIL_RAG", extra={"source": "pinecone", "chunks": len(parts)})
        return combined, sources

    logger.info("EMAIL_RAG", extra={"source": "none"})
    return "", []


def generate_email_draft(
    draft: dict,
    rag_context: str,
    user_id: str | None = None,
) -> dict:
    """Generate subject and body from RAG context using LLM."""
    topic = draft.get("topic") or draft.get("knowledge_request") or "general information"

    prompt = f"""You are a professional email writing assistant for SyncOps.

Topic: {topic}
Recipients: {', '.join(draft.get('to', [])) or 'unknown'}

Knowledge base content to include in the email:
{rag_context or '(No specific knowledge retrieved — write a brief professional note asking for clarification on content.)'}

Write a professional, concise email based ONLY on the knowledge above.
Rules:
- Do not invent facts not in the knowledge content.
- If knowledge is empty, write a short placeholder noting information will follow.
- Tone: professional, friendly, clear.
- Include a greeting and sign-off.

Return ONLY valid JSON:
{{
  "subject": "Generated subject line",
  "body": "Full email body text"
}}"""

    raw = chat("email_draft", [{"role": "user", "content": prompt}], user_id=user_id)
    result = _extract_json(raw)
    if not result:
        subject = draft.get("subject") or f"Information about {topic}"
        body = rag_context or f"Hello,\n\nPlease find information regarding {topic}.\n\nBest regards"
        return {"subject": subject, "body": body}

    return {
        "subject": result.get("subject") or draft.get("subject") or f"Information about {topic}",
        "body": result.get("body") or draft.get("body", ""),
    }


def _format_preview(draft: dict) -> str:
    to_line = ", ".join(draft.get("to", [])) or "None"
    cc_line = ", ".join(draft.get("cc", [])) or "None"
    bcc_line = ", ".join(draft.get("bcc", [])) or "None"
    return (
        f"To: {to_line}\n"
        f"CC: {cc_line}\n"
        f"BCC: {bcc_line}\n"
        f"Subject: {draft.get('subject', '')}\n\n"
        f"Message:\n{draft.get('body', '')}"
    )


def _preview_response(draft: dict, intro: str | None = None) -> str:
    header = intro or "I've prepared the following email:"
    return (
        f"{header}\n\n"
        f"{_format_preview(draft)}\n\n"
        "Would you like me to send this email?"
    )


def _success_message(result: dict) -> str:
    return (
        "Email sent successfully.\n\n"
        f"To:\n{', '.join(result.get('to', []))}\n\n"
        f"Subject:\n{result.get('subject', '')}"
    )


def _failure_message() -> str:
    return (
        "I couldn't send the email due to a connection or authentication issue. "
        "Please try again."
    )


def _ask_missing(missing: str) -> str:
    prompts = {
        "recipient": "Who would you like to send this email to? Please provide one or more email addresses.",
        "topic": "What would you like the email to be about?",
        "clarification": "I couldn't find specific information about that in the knowledge base. Could you clarify what you'd like the email to include?",
    }
    return prompts.get(missing, prompts["topic"])


def _apply_modification_llm(
    draft: dict,
    message: str,
    user_id: str | None = None,
) -> dict:
    """Apply natural-language modifications to the draft."""
    prompt = f"""You are editing an email draft based on user instructions.

Current draft:
Subject: {draft.get('subject', '')}
Body:
{draft.get('body', '')}

User instruction: {message}

Return ONLY valid JSON with updated fields:
{{
  "subject": "updated or same subject",
  "body": "updated or same body"
}}"""

    raw = chat("email_modify", [{"role": "user", "content": prompt}], user_id=user_id)
    result = _extract_json(raw)
    updated = draft.copy()
    if result:
        if result.get("subject"):
            updated["subject"] = result["subject"]
        if result.get("body"):
            updated["body"] = result["body"]
    return updated


def process_email_flow(
    conversation_id: str,
    question: str,
    conversation: dict,
    history: list[dict] | None = None,
    user_id: str | None = None,
) -> str:
    from services.conversation_service import (
        clear_pending_question,
        reset_email_state,
        set_pending_question,
        update_email_data,
        update_email_state,
    )

    history = history or []
    draft = conversation.get("email_data") or initial_email_draft()
    sub_intent = classify_email_sub_intent(question, draft)

    logger.info(
        "EMAIL_STATE",
        extra={
            "conversation_id": conversation_id,
            "sub_intent": sub_intent,
            "awaiting_confirmation": draft.get("awaiting_confirmation"),
            "to": draft.get("to"),
            "topic": draft.get("topic"),
        },
    )

    if sub_intent == "cancel":
        reset_email_state(conversation_id)
        clear_pending_question(conversation_id)
        return "Okay, I've cancelled the email. Let me know if you'd like to compose a new one."

    if sub_intent == "confirm" and draft.get("awaiting_confirmation"):
        result = send_email(
            to=draft.get("to", []),
            subject=draft.get("subject", ""),
            body=draft.get("body", ""),
            cc=draft.get("cc", []),
            bcc=draft.get("bcc", []),
        )
        reset_email_state(conversation_id)
        clear_pending_question(conversation_id)
        if result.get("success"):
            return _success_message(result)
        return _failure_message()

    extracted = extract_email_intent_llm(question, history, draft, user_id=user_id)
    draft = _merge_extraction(draft, extracted)

    if sub_intent == "modify" or extracted.get("intent") == "modify":
        draft = _apply_modification_llm(draft, question, user_id=user_id)
        draft["awaiting_confirmation"] = True
        update_email_data(conversation_id, draft)
        update_email_state(conversation_id, True, "draft_ready", draft)
        set_pending_question(
            conversation_id,
            build_pending_question("email_draft_confirmation"),
        )
        return _preview_response(draft, "I've updated the email draft:")

    has_recipients = bool(draft.get("to"))
    knowledge_query = draft.get("knowledge_request") or draft.get("topic")
    references_previous = extracted.get("references_previous_answer", False)

    if not has_recipients:
        update_email_data(conversation_id, draft)
        update_email_state(conversation_id, True, "needs_recipient", draft)
        set_pending_question(
            conversation_id,
            build_pending_question("email_missing_recipient"),
        )
        return _ask_missing("recipient")

    if not knowledge_query and not references_previous and not draft.get("body"):
        update_email_data(conversation_id, draft)
        update_email_state(conversation_id, True, "needs_topic", draft)
        set_pending_question(
            conversation_id,
            build_pending_question("email_missing_topic"),
        )
        return _ask_missing("topic")

    search_query = knowledge_query or draft.get("topic") or question
    rag_context, rag_sources = retrieve_email_context(
        search_query,
        user_id or "",
        history=history,
        use_previous_answer=references_previous,
        conversation=conversation,
    )

    if not rag_context and not draft.get("body"):
        update_email_data(conversation_id, draft)
        update_email_state(conversation_id, True, "needs_clarification", draft)
        return _ask_missing("clarification")

    if not draft.get("body") or knowledge_query or references_previous:
        generated = generate_email_draft(draft, rag_context, user_id=user_id)
        draft["subject"] = generated["subject"]
        draft["body"] = generated["body"]
        draft["rag_context"] = rag_context
        draft["rag_sources"] = rag_sources

    draft["awaiting_confirmation"] = True
    update_email_data(conversation_id, draft)
    update_email_state(conversation_id, True, "draft_ready", draft)
    set_pending_question(
        conversation_id,
        build_pending_question("email_draft_confirmation"),
    )

    intro = "I've prepared the following email based on our knowledge base:"
    if references_previous:
        intro = "I've prepared the following email based on our previous conversation:"
    return _preview_response(draft, intro)


# Legacy exports for tests that import extract_email_entities
def extract_email_entities(message: str) -> dict:
    """Deprecated regex helper — prefer extract_email_intent_llm."""
    from services.email_utils import parse_email_addresses

    emails = parse_email_addresses(message)
    return {
        "to": emails,
        "cc": [],
        "bcc": [],
        "subject": None,
        "body": None,
    }


def merge_email_state(existing: dict, new_data: dict) -> dict:
    merged = existing.copy()
    for key, value in new_data.items():
        if value is None:
            continue
        if key in {"to", "cc", "bcc"} and isinstance(value, list) and value:
            merged[key] = value
        elif isinstance(value, str) and value.strip():
            merged[key] = value.strip()
    return merged
