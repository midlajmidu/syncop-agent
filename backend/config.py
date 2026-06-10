import os
from pathlib import Path
from dotenv import load_dotenv

# Load environment variables from .env file
env_path = Path(__file__).parent / ".env"
if env_path.exists():
    load_dotenv(dotenv_path=env_path)
else:
    load_dotenv()

class Settings:
    # MongoDB Configuration
    MONGO_URI: str = os.getenv("MONGO_URI", "mongodb://localhost:27017")
    MONGO_DB_NAME: str = os.getenv("MONGO_DB_NAME", "syncops_rag")

    # Redis Configuration
    REDIS_HOST: str = os.getenv("REDIS_HOST", "localhost")
    REDIS_PORT: int = int(os.getenv("REDIS_PORT", 6379))

    # JWT Authentication Configuration
    JWT_SECRET_KEY: str = os.getenv("JWT_SECRET_KEY", "syncops-secret-key")
    ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 60 * 24

    # Calendly API Configuration
    CALENDLY_TOKEN: str = os.getenv("CALENDLY_TOKEN", "")
    CALENDLY_USER_URI: str = os.getenv("CALENDLY_USER_URI", "")

    # Weather API Configuration (WeatherAPI.com)
    WEATHER_API_KEY: str = os.getenv("WEATHER_API_KEY", "cec940cbc8564415b9571036260306")
    WEATHER_DEFAULT_CITY: str = os.getenv("WEATHER_DEFAULT_CITY", "Kochi")

    # Gmail SMTP Configuration
    EMAIL_ADDRESS: str = os.getenv("EMAIL_ADDRESS", "")
    EMAIL_APP_PASSWORD: str = os.getenv("EMAIL_APP_PASSWORD", "")

    # Pinecone Vector DB Configuration
    PINECONE_API_KEY: str = os.getenv("PINECONE_API_KEY", "pcsk_6Bt33B_UUrFjLFUKXHdJFAjST7etv4xwxPAHJ2W59UjYN8QmH4Lfegm3infHkZKtzPfHiY")
    PINECONE_INDEX_NAME: str = os.getenv("PINECONE_INDEX_NAME", "syncops-rag")

    # Ollama Configuration
    OLLAMA_BASE_URL: str = os.getenv("OLLAMA_BASE_URL", "http://localhost:11434")
    OLLAMA_MODEL: str = os.getenv("OLLAMA_MODEL", "qwen:1.7b")
    OLLAMA_EMBEDDING_MODEL: str = os.getenv("OLLAMA_EMBEDDING_MODEL", "nomic-embed-text")

    # Rate Limiting Configuration
    CHAT_REQUESTS_PER_MINUTE: int = int(os.getenv("CHAT_REQUESTS_PER_MINUTE", "60"))
    CHAT_TOKENS_PER_MINUTE: int = int(os.getenv("CHAT_TOKENS_PER_MINUTE", "60000"))
    UPLOADS_PER_HOUR: int = int(os.getenv("UPLOADS_PER_HOUR", "20"))
    AUTH_REQUESTS_PER_MINUTE: int = int(os.getenv("AUTH_REQUESTS_PER_MINUTE", "15"))
    DOC_PROCESS_PER_MINUTE: int = int(os.getenv("DOC_PROCESS_PER_MINUTE", "5"))

settings = Settings()
