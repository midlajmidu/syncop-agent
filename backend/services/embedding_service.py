from services.ollama_service import create_embedding as ollama_create_embedding


def create_embedding(text: str) -> list[float]:
    return ollama_create_embedding(text)
