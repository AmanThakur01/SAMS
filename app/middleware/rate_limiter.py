from fastapi import Request, HTTPException, status
import time
from collections import defaultdict
from threading import Lock

# Simple in-memory rate limiter (use Redis in production)
_request_counts: dict = defaultdict(list)
_lock = Lock()

RATE_LIMIT_REQUESTS = 100
RATE_LIMIT_WINDOW = 60  # seconds


def rate_limit_middleware(request: Request):
    client_ip = request.client.host if request.client else "unknown"
    now = time.time()
    window_start = now - RATE_LIMIT_WINDOW

    with _lock:
        # Clean old requests
        _request_counts[client_ip] = [t for t in _request_counts[client_ip] if t > window_start]

        if len(_request_counts[client_ip]) >= RATE_LIMIT_REQUESTS:
            raise HTTPException(
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                detail="Too many requests. Please slow down.",
            )

        _request_counts[client_ip].append(now)
