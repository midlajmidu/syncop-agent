"""
Ollama LLM and embedding client for SyncOps Agent.

Uses Qwen 1.7B for chat completions and nomic-embed-text for vector embeddings.
"""
import time
from datetime import datetime, timezone

from ollama import Client

from config import settings
from database.mongodb import db

_client: Client | None = None


def get_ollama_client() -> Client:
    global _client
    if _client is None:
        _client = Client(host=settings.OLLAMA_BASE_URL)
    return _client


def log_llm_call(
    prompt_name: str,
    model: str,
    prompt_tokens: int,
    completion_tokens: int,
    latency: float,
    user_id: str | None = None,
) -> None:
    """Log LLM usage metadata for audits and rate limiting."""
    metrics = {
        "user_id": user_id,
        "prompt_name": prompt_name,
        "model": model,
        "prompt_tokens": prompt_tokens,
        "completion_tokens": completion_tokens,
        "total_tokens": prompt_tokens + completion_tokens,
        "latency_seconds": latency,
        "cost_usd": 0.0,
        "provider": "ollama",
        "timestamp": datetime.now(timezone.utc),
    }
    try:
        db.llm_metrics.insert_one(metrics)
    except Exception as e:
        print(f"Failed to log LLM metrics: {e}")


def _estimate_tokens(text: str) -> int:
    """Rough token estimate when the provider does not return usage."""
    return max(1, len(text) // 4)


def chat(
    prompt_name: str,
    messages: list,
    temperature: float = 0.0,
    user_id: str | None = None,
) -> str:
    """Execute a chat completion against Ollama and return stripped content."""
    client = get_ollama_client()
    model = settings.OLLAMA_MODEL

    start_time = time.time()
    response = client.chat(
        model=model,
        messages=messages,
        options={"temperature": temperature},
    )
    latency = time.time() - start_time

    content = response.message.content.strip()
    prompt_text = " ".join(m.get("content", "") for m in messages)
    prompt_tokens = _estimate_tokens(prompt_text)
    completion_tokens = _estimate_tokens(content)

    log_llm_call(prompt_name, model, prompt_tokens, completion_tokens, latency, user_id)
    return content


def create_embedding(text: str) -> list[float]:
    """Generate text embeddings via nomic-embed-text."""
    client = get_ollama_client()
    model = settings.OLLAMA_EMBEDDING_MODEL

    start_time = time.time()
    response = client.embeddings(model=model, prompt=text)
    latency = time.time() - start_time

    prompt_tokens = _estimate_tokens(text)
    log_llm_call("embeddings", model, prompt_tokens, 0, latency)

    return response.embedding
