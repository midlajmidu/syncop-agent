from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from fastapi.middleware.cors import CORSMiddleware
from logger import logger

from routes.agents import router as agent_router
from routes.documents import router as document_router
from routes.qa import router as qa_router
from routes.conversations import router as conversation_router
from routes.chat import router as chat_router
from routes.auth import router as auth_router

app = FastAPI(
    title="SyncOps Agent Platform",
    description="Production-ready multi-tenant AI agent API powered by Ollama",
    version="1.0.0"
)

# Enable CORS for local and production client access
app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:3000",
        "http://localhost:3001",
        "http://127.0.0.1:3000",
        "http://127.0.0.1:3001",
        "http://localhost:5173",
        "http://127.0.0.1:5173",
    ],
    allow_origin_regex=r"http://(localhost|127\.0\.0\.1|192\.168\.\d+\.\d+|172\.\d+\.\d+\.\d+):\d+",
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

@app.exception_handler(Exception)
async def global_exception_handler(request: Request, exc: Exception):
    # Log the full exception details internally
    logger.error(
        f"Unhandled exception: {str(exc)}", 
        {"path": request.url.path, "method": request.method},
        exc_info=True
    )
    # Hide details from the client
    return JSONResponse(
        status_code=500,
        content={"detail": "Internal server error"}
    )

# Middleware for request/response logging
@app.middleware("http")
async def log_requests(request: Request, call_next):
    logger.info(f"Incoming Request: {request.method} {request.url.path}")
    response = await call_next(request)
    logger.info(f"Outgoing Response: {response.status_code}")
    return response

app.include_router(agent_router)
app.include_router(document_router)
app.include_router(qa_router, tags=["QA"])
app.include_router(conversation_router, tags=["Conversations"])
app.include_router(chat_router, tags=["Chat"])
app.include_router(auth_router)