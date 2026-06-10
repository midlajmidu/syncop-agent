import time
import threading
from datetime import datetime, timedelta
from fastapi import Request, HTTPException, status, Depends

from config import settings
from database.mongodb import db
from dependencies.auth import get_current_user

class SlidingWindowLimiter:
    def __init__(self):
        self._lock = threading.Lock()
        # Maps (limiter_name, identifier) -> list of timestamps
        self._history = {}

    def is_allowed(self, name: str, identifier: str, limit: int, window_seconds: int) -> bool:
        if limit <= 0:
            return True
        now = time.time()
        boundary = now - window_seconds
        key = (name, identifier)
        with self._lock:
            timestamps = self._history.get(key, [])
            # Filter out expired timestamps
            timestamps = [t for t in timestamps if t > boundary]
            if len(timestamps) >= limit:
                return False
            timestamps.append(now)
            self._history[key] = timestamps
            return True

# Singleton limiter instance
limiter = SlidingWindowLimiter()

def get_client_ip(request: Request) -> str:
    """Extract client IP from request headers or client details."""
    forwarded = request.headers.get("X-Forwarded-For")
    if forwarded:
        return forwarded.split(",")[0].strip()
    return request.client.host if request.client else "unknown"

# ─── Auth Rate Limiter (IP-based, since user is not logged in yet) ────────────
def check_auth_rate_limit(request: Request):
    ip = get_client_ip(request)
    limit = settings.AUTH_REQUESTS_PER_MINUTE
    if not limiter.is_allowed("auth", ip, limit, 60):
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="Too many authentication requests. Please try again later."
        )

# ─── Chat Rate Limiter (Requests & Tokens) ───────────────────────────────────
def check_chat_rate_limit(request: Request, current_user=Depends(get_current_user)):
    user_id = str(current_user["_id"])
    
    # 1. Request rate limiting
    req_limit = settings.CHAT_REQUESTS_PER_MINUTE
    if not limiter.is_allowed("chat_requests", user_id, req_limit, 60):
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="Too many chat requests. Please try again later."
        )

    # 2. Token rate limiting (sliding window over last 60 seconds)
    token_limit = settings.CHAT_TOKENS_PER_MINUTE
    if token_limit > 0:
        boundary = datetime.utcnow() - timedelta(seconds=60)
        pipeline = [
            {"$match": {
                "user_id": user_id,
                "timestamp": {"$gte": boundary}
            }},
            {"$group": {
                "_id": None,
                "total_tokens": {"$sum": "$total_tokens"}
            }}
        ]
        try:
            cursor = db.llm_metrics.aggregate(pipeline)
            res = list(cursor)
            used_tokens = res[0].get("total_tokens", 0) if res else 0
            if used_tokens >= token_limit:
                raise HTTPException(
                    status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                    detail=f"Rate limit exceeded: You have used {used_tokens} tokens in the last minute. Limit is {token_limit}."
                )
        except HTTPException:
            raise
        except Exception as e:
            print(f"Error checking token rate limit: {e}")
            # Do not block request on MongoDB check failure to ensure resilience

# ─── Upload Rate Limiter (Requests per Hour) ──────────────────────────────────
def check_upload_rate_limit(request: Request, current_user=Depends(get_current_user)):
    user_id = str(current_user["_id"])
    limit = settings.UPLOADS_PER_HOUR
    if not limiter.is_allowed("uploads", user_id, limit, 3600):
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="File upload rate limit exceeded. Please try again later."
        )

# ─── Document Process Rate Limiter (Requests per Minute) ──────────────────────
def check_process_rate_limit(request: Request, current_user=Depends(get_current_user)):
    user_id = str(current_user["_id"])
    limit = settings.DOC_PROCESS_PER_MINUTE
    if not limiter.is_allowed("process", user_id, limit, 60):
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="Document processing rate limit exceeded. Please try again later."
        )
