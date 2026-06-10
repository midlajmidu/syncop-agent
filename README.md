# SyncOps Agent

SyncOps Agent is a multi-tenant AI assistant platform powered by **FastAPI**, **LangGraph**, **Pinecone**, **MongoDB**, **Redis**, **AWS S3**, **Ollama**, and **Qwen 1.7B**.

It provides a production-ready conversational agent with RAG document Q&A, Calendly booking, Gmail email composition, weather tools, and persistent multi-turn memory — all running on local Ollama models with no OpenAI dependency.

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

### Environment Variables

Copy the example file and fill in your values:

```bash
cp .env.example .env
```

```env
MONGODB_URI=mongodb://localhost:27017
MONGO_DB_NAME=syncops_rag

PINECONE_API_KEY=
PINECONE_INDEX_NAME=syncops-rag

REDIS_HOST=localhost
REDIS_PORT=6379

AWS_ACCESS_KEY_ID=
AWS_SECRET_ACCESS_KEY=

OLLAMA_BASE_URL=http://localhost:11434
OLLAMA_MODEL=qwen:1.7b
OLLAMA_EMBEDDING_MODEL=nomic-embed-text

CALENDLY_TOKEN=
CALENDLY_USER_URI=

EMAIL_ADDRESS=
EMAIL_APP_PASSWORD=

JWT_SECRET_KEY=change-me-in-production
```

> **Pinecone note:** Create your index with dimension **768** and metric **cosine** to match `nomic-embed-text`. Re-index documents after switching embedding models.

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
│   ├── .env.example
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
