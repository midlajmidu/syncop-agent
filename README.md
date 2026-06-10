# SyncOps Agent

SyncOps Agent is a multi-tenant AI assistant platform powered by **FastAPI**, **LangGraph**, **Pinecone**, **MongoDB**, **Redis**, **AWS S3**, **Ollama**, and **Qwen 1.7B**.

It provides a production-ready conversational agent with RAG document Q&A, Calendly booking, Gmail email composition, weather tools, and persistent multi-turn memory — all running on local Ollama models with no OpenAI dependency.

> **Security:** This repository does not include any `.env` files or API keys. Create your own local `backend/.env` file (never commit it) using the configuration below.

---

## Features

### RAG

- Document upload (PDF, DOCX)
- PDF processing and chunking
- Semantic search with Pinecone
- `nomic-embed-text` embeddings via Ollama

### Conversational AI

- Context-aware multi-turn conversations
- Persistent booking, email, and RAG memory
- Interruptible and resumable workflows
- Intent-first routing with LangGraph

### Booking Assistant

- Calendly integration
- Dynamic slot filling
- Availability queries with stored date memory

### Email Assistant

- Gmail SMTP delivery
- AI-generated drafts from RAG context
- Natural-language composition and confirmation

### Tool Calling

- Weather (WeatherAPI.com)
- Calendar / datetime
- Extensible tool architecture

---

## Architecture

```
frontend/          React + Vite chat UI
backend/
  main.py          FastAPI application
  services/
    ollama_service.py    Qwen 1.7B chat + nomic-embed-text
    langgraph_service.py LangGraph routing
    chat_service.py      Intent router + memory
    booking_agent.py     Calendly booking flow
    email_agent.py       RAG-powered email agent
  routes/            REST API endpoints
  workers/           Async document processing
```

---

## Prerequisites

- Python 3.11+
- Node.js 18+
- MongoDB
- Redis
- [Ollama](https://ollama.com)
- Pinecone account (index with **768 dimensions** for `nomic-embed-text`)

---

## Installation

### Clone

```bash
git clone git@github.com:midlajmidu/syncop-agent.git
cd syncop-agent
```

### Backend — Virtual Environment

```bash
cd backend
python -m venv venv
source venv/bin/activate   # Windows: venv\Scripts\activate
pip install -r requirements.txt
```

### Install Ollama

**Linux / macOS:**

```bash
curl -fsSL https://ollama.com/install.sh | sh
```

Verify:

```bash
ollama --version
```

### Pull Models

```bash
ollama pull qwen:1.7b
ollama pull nomic-embed-text
```

### Start Ollama

```bash
ollama serve
```

---

## Environment Configuration

**Do not commit `.env` files to Git.** Create a local file at `backend/.env` with your own values.

### Step 1 — Create the file

```bash
cd backend
touch .env
```

### Step 2 — Add variables

Copy the template below into `backend/.env` and replace placeholder values with your credentials.

```env
# ─── MongoDB ───────────────────────────────────────────────────────────────
MONGO_URI=mongodb://localhost:27017
MONGO_DB_NAME=syncops_rag

# ─── Redis ─────────────────────────────────────────────────────────────────
REDIS_HOST=localhost
REDIS_PORT=6379

# ─── JWT Authentication ────────────────────────────────────────────────────
# Use a long random string in production (e.g. openssl rand -hex 32)
JWT_SECRET_KEY=your-secret-key-here

# ─── Pinecone (vector search) ────────────────────────────────────────────────
# Get your API key from https://app.pinecone.io
# Create an index with dimension 768 and metric cosine (nomic-embed-text)
PINECONE_API_KEY=your-pinecone-api-key
PINECONE_INDEX_NAME=syncops-rag

# ─── Ollama (local LLM + embeddings) ───────────────────────────────────────
OLLAMA_BASE_URL=http://localhost:11434
OLLAMA_MODEL=qwen:1.7b
OLLAMA_EMBEDDING_MODEL=nomic-embed-text

# ─── Calendly (booking) ────────────────────────────────────────────────────
# Personal Access Token from https://calendly.com/integrations/api_webhooks
CALENDLY_TOKEN=your-calendly-personal-access-token
CALENDLY_USER_URI=https://api.calendly.com/users/your-user-uuid

# ─── Gmail SMTP (email sending) ────────────────────────────────────────────
# Use a Google App Password (not your regular Gmail password)
# https://support.google.com/accounts/answer/185833
EMAIL_ADDRESS=your-email@gmail.com
EMAIL_APP_PASSWORD=your-16-char-app-password

# ─── Weather API ───────────────────────────────────────────────────────────
# Free key from https://www.weatherapi.com/my/
WEATHER_API_KEY=your-weatherapi-key
WEATHER_DEFAULT_CITY=Kochi

# ─── Rate limiting (optional — defaults shown) ─────────────────────────────
CHAT_REQUESTS_PER_MINUTE=60
CHAT_TOKENS_PER_MINUTE=60000
UPLOADS_PER_HOUR=20
AUTH_REQUESTS_PER_MINUTE=15
DOC_PROCESS_PER_MINUTE=5
```

### Variable reference

| Variable | Required | Description |
|----------|----------|-------------|
| `MONGO_URI` | Yes | MongoDB connection string |
| `MONGO_DB_NAME` | No | Database name (default: `syncops_rag`) |
| `REDIS_HOST` | Yes | Redis host for workers / caching |
| `REDIS_PORT` | No | Redis port (default: `6379`) |
| `JWT_SECRET_KEY` | Yes | Secret for signing JWT auth tokens |
| `PINECONE_API_KEY` | Yes | Pinecone API key for vector search |
| `PINECONE_INDEX_NAME` | No | Pinecone index name (default: `syncops-rag`) |
| `OLLAMA_BASE_URL` | No | Ollama server URL (default: `http://localhost:11434`) |
| `OLLAMA_MODEL` | No | Chat model (default: `qwen:1.7b`) |
| `OLLAMA_EMBEDDING_MODEL` | No | Embedding model (default: `nomic-embed-text`) |
| `CALENDLY_TOKEN` | For booking | Calendly Personal Access Token |
| `CALENDLY_USER_URI` | For booking | Your Calendly user API URI |
| `EMAIL_ADDRESS` | For email | Gmail address used to send mail |
| `EMAIL_APP_PASSWORD` | For email | Gmail App Password (spaces optional) |
| `WEATHER_API_KEY` | For weather | WeatherAPI.com API key |
| `WEATHER_DEFAULT_CITY` | No | Default city when none specified |
| `CHAT_REQUESTS_PER_MINUTE` | No | Max chat requests per user per minute |
| `CHAT_TOKENS_PER_MINUTE` | No | Max LLM tokens per user per minute |
| `UPLOADS_PER_HOUR` | No | Max document uploads per hour |
| `AUTH_REQUESTS_PER_MINUTE` | No | Max login/register attempts per minute |
| `DOC_PROCESS_PER_MINUTE` | No | Max document processing jobs per minute |

### Where to get API keys

| Service | URL |
|---------|-----|
| Pinecone | https://app.pinecone.io |
| Calendly | https://calendly.com/integrations/api_webhooks |
| Gmail App Password | https://support.google.com/accounts/answer/185833 |
| WeatherAPI | https://www.weatherapi.com/my/ |
| Ollama | Local — no key required |

### Pinecone index setup

Create your Pinecone index with:

- **Dimensions:** `768` (required for `nomic-embed-text`)
- **Metric:** `cosine`

Re-upload and re-index documents after changing embedding models.

---

## Running the Application

### Backend

```bash
cd backend
uvicorn main:app --reload --host 127.0.0.1 --port 8000
```

API docs: [http://127.0.0.1:8000/docs](http://127.0.0.1:8000/docs)

### Frontend

```bash
cd frontend
npm install
npm run dev
```

Open [http://127.0.0.1:5173](http://127.0.0.1:5173)

The Vite dev server proxies API requests to the backend on `127.0.0.1:8000`.

---

## Testing

```bash
cd backend
python -m pytest tests/ -v
```

---

## API Overview

| Endpoint | Description |
|----------|-------------|
| `POST /auth/register` | User registration |
| `POST /auth/login` | JWT authentication |
| `POST /chat` | Send a message to SyncOps Assistant |
| `GET /conversations` | List conversations |
| `POST /documents/upload` | Upload knowledge-base documents |
| `GET /documents` | List uploaded documents |
| `POST /qa` | Manage QA pairs |

---

## Project Structure

```
syncop-agent/
├── backend/
│   ├── main.py
│   ├── config.py
│   ├── requirements.txt
│   ├── routes/
│   ├── services/
│   ├── tools/
│   ├── workers/
│   └── tests/
├── frontend/
│   ├── src/
│   └── package.json
└── README.md
```

---

## License

Proprietary — SyncOps Agent Platform.
