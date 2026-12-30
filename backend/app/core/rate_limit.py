"""Sliding-window API rate limiting middleware."""
from __future__ import annotations

import threading
import time
from collections import deque
from typing import Deque, Dict

from fastapi import Request
from fastapi.responses import JSONResponse
from starlette.middleware.base import BaseHTTPMiddleware

from app.core.config import get_settings


class RateLimitMiddleware(BaseHTTPMiddleware):
    def __init__(self, app) -> None:
        super().__init__(app)
        self._lock = threading.Lock()
        self._buckets: Dict[str, Deque[float]] = {}

    async def dispatch(self, request: Request, call_next):
        settings = get_settings()
        if settings.environment.lower() == "testing":
            return await call_next(request)

        path = request.url.path
        if path in ("/api/v1/health", "/api/v1/ready", "/docs", "/openapi.json", "/redoc"):
            return await call_next(request)

        client_ip = request.client.host if request.client else "unknown"
        is_auth = path.startswith(f"{settings.api_prefix}/auth/")
        limit = settings.auth_rate_limit_per_minute if is_auth else settings.rate_limit_per_minute
        bucket_key = f"{client_ip}:{'auth' if is_auth else 'api'}"
        now = time.monotonic()
        window_start = now - 60.0

        with self._lock:
            dq = self._buckets.setdefault(bucket_key, deque())
            while dq and dq[0] < window_start:
                dq.popleft()
            if len(dq) >= limit:
                return JSONResponse(
                    status_code=429,
                    content={
                        "success": False,
                        "error": {
                            "code": "RATE_LIMITED",
                            "message": "Too many requests. Please wait a moment and try again.",
                            "details": {"limit_per_minute": limit},
                        },
                    },
                    headers={"Retry-After": "60"},
                )
            dq.append(now)

        response = await call_next(request)
        return response
