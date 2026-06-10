from services.ollama_service import chat
from datetime import datetime


# ─── Helpers ──────────────────────────────────────────────────────────────────

def _format_history_block(history: list[dict]) -> str:
    """
    Render conversation history as a readable dialogue block.

    Injecting history into every LLM prompt enables:
    - Pronoun resolution  ("it", "that", "the one you mentioned")
    - Follow-up questions ("what about the next one?", "and tomorrow?")
    - Reference resolution ("the first option", "the meeting we discussed")
    - Contextual answers  ("yes" after a confirmation prompt)
    """
    if not history:
        return ""
    lines = []
    for msg in history:
        label = "User" if msg["role"] == "user" else "Assistant"
        lines.append(f"{label}: {msg['content']}")
    return "\n".join(lines)


# ─── RAG / Knowledge Answer ───────────────────────────────────────────────────

def generate_answer(question: str, context: str, history: list[dict] = None, user_id: str = None) -> str:
    """
    Generate a grounded answer from retrieved document context.
    History is injected so the model can resolve follow-up references.
    When context is empty, falls back to a dynamic, context-aware response
    instead of a static hardcoded fallback string.
    """
    if not context or not context.strip():
        return generate_dynamic_fallback(question, user_id=user_id)

    history_block = _format_history_block(history or [])
    history_section = (
        f"\nConversation so far:\n{history_block}\n" if history_block else ""
    )

    prompt = f"""You are a strict QA assistant. Your task is to answer the user's question based ONLY on the provided context block.
{history_section}
CRITICAL RULES:
1. Ground your response 100% in the provided Context.
2. If the answer cannot be explicitly found in the Context, or if the context is insufficient, respond in a natural, conversational way explaining that you don't have information specifically about that topic in your available knowledge base. Do NOT use a boilerplate sentence — tailor your response to what the user actually asked.
3. Do NOT use your own prior knowledge or invent any facts.
4. Do NOT say "Based on the context" or refer to the context. Just answer directly.

Context:
{context}

Current Question:
{question}

Answer:"""

    return chat("generate_answer", [{"role": "user", "content": prompt}], user_id=user_id)


# ─── Conversational Response ──────────────────────────────────────────────────

def generate_conversational_response(intent: str, question: str, user_id: str = None) -> str:
    """
    Generate a natural, friendly response for non-document intents:
    greeting, identity, human_handoff.
    Never performs document retrieval. Stays grounded to the assistant's role.
    """
    intent_instructions = {
        "greeting": """The user sent a greeting or pleasantry.
Respond warmly and naturally, matching their tone (morning greeting, farewell, thank you, etc.).
Introduce yourself briefly as the SyncOps Assistant if it fits naturally.
Invite them to ask a question or let you know how you can help.
Keep it short and friendly. Do not mention documents or limitations.""",

        "identity": """The user is asking who you are or what you can do.
Introduce yourself as the SyncOps Assistant.
Explain that you can:
- Answer questions from the SyncOps knowledge base and uploaded documents
- Help with booking and scheduling meetings
- Assist with other supported services
Keep it concise and approachable.""",

        "thanks": """The user is thanking you.
Respond warmly and briefly.
Let them know you're happy to help and invite them to ask if they need anything else.""",

        "goodbye": """The user is saying goodbye.
Respond politely and warmly.
Wish them well and let them know you're here if they need help later.""",

        "human_handoff": """The user wants to speak to a human or be transferred to support.
Acknowledge their request politely.
Explain that you cannot directly connect them to a human representative.
Offer to continue helping with anything in the SyncOps knowledge base or supported services.
Be empathetic and professional.""",
    }

    instruction = intent_instructions.get(
        intent,
        "Respond helpfully and politely. You are the SyncOps Assistant."
    )

    prompt = f"""You are the SyncOps Assistant — a professional, friendly AI assistant.

{instruction}

User message: "{question}"

Response:"""

    return chat("generate_conversational_response", [{"role": "user", "content": prompt}], user_id=user_id)


# ─── Dynamic Out-of-Scope Fallback ───────────────────────────────────────────

def generate_dynamic_fallback(question: str, user_id: str = None) -> str:
    """
    Generate a context-aware fallback when a question is out of scope or
    when no relevant document context was retrieved.

    Instead of a static hardcoded sentence, the LLM acknowledges *what* the
    user asked and *why* the assistant cannot answer it.
    """
    prompt = f"""You are the SyncOps Assistant — a professional, friendly AI assistant.

The user asked: "{question}"

You cannot answer this question because it is outside your scope. Your responses are strictly limited to:
- Information available in the SyncOps knowledge base and uploaded documents
- Supported actions like meeting bookings and scheduling

Instructions:
- Do NOT use the phrase "I could not find this information in the uploaded documents."
- Acknowledge what the user asked in a natural, empathetic way.
- Briefly explain why you cannot help (e.g. you don't have live data, it's outside your knowledge base, it requires a human, etc.).
- Offer to help with something you CAN assist with.
- Keep it concise (2–3 sentences max).
- Never fabricate information.

Response:"""

    return chat("generate_dynamic_fallback", [{"role": "user", "content": prompt}], user_id=user_id)




# ─── Tool Response (Weather, Calendar, Datetime) ──────────────────────────────

def generate_tool_response(
    question: str, tool_result: str, history: list[dict] = None, user_id: str = None
) -> str:
    """
    Generate a natural language response from a tool call result.
    History allows the model to handle follow-up questions like
    "what about tomorrow?" or "is that warmer than yesterday?".
    """
    current_time = datetime.now().strftime("%A, %d %B %Y %I:%M %p")

    history_block = _format_history_block(history or [])
    history_section = (
        f"\nConversation so far:\n{history_block}\n" if history_block else ""
    )

    prompt = f"""You are a helpful AI assistant.

Current Date and Time: {current_time}
{history_section}
User Question: {question}

Tool Result: {tool_result}

Instructions:
- Answer naturally, incorporating any relevant context from the conversation history.
- Use the current date and time when relevant.
- Do not show raw JSON.
- Do not mention tool output.
- Summarize clearly.
- If the question references something from earlier in the conversation (e.g. "what about tomorrow?", "and for that city?"), use the history to resolve what is being referred to.

Answer:"""

    return chat("generate_tool_response", [{"role": "user", "content": prompt}], user_id=user_id)


# ─── QA Response ──────────────────────────────────────────────────────────────

def generate_qa_response(
    question: str, qa_answer: str, history: list[dict] = None, user_id: str = None
) -> str:
    """
    Generate a natural, professional response from a matched QA pair.
    History enables follow-up elaboration and reference resolution.
    """
    history_block = _format_history_block(history or [])
    history_section = (
        f"\nConversation so far:\n{history_block}\n" if history_block else ""
    )

    prompt = f"""You are a helpful AI assistant.
{history_section}
User Question: {question}

Knowledge Base Answer: {qa_answer}

Answer naturally and professionally.
Do not invent information. Use only the provided answer.
If the question is a follow-up referencing something earlier in the conversation,
acknowledge the connection naturally.

Answer:"""

    return chat("generate_qa_response", [{"role": "user", "content": prompt}], user_id=user_id)