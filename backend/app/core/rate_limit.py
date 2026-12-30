"""Sliding-window API rate limiting middleware (proxy-aware & memory-bounded)."""
from __future__ import annotations

import threading
import time
from collections import deque
from typing import Deque, Dict

from fastapi import Request
from fastapi.responses import JSONResponse
from starlette.middleware.base import BaseHTTPMiddleware

from app.core.config import get_settings


def _extract_client_ip(request: Request) -> str:
    forwarded = request.headers.get("x-forwarded-for")
    if forwarded:
        first_ip = forwarded.split(",", 1)[0].strip()
        if first_ip:
            return first_ip
    real_ip = request.headers.get("x-real-ip")
    if real_ip and real_ip.strip():
        return real_ip.strip()
    return request.client.host if request.client else "unknown"


class RateLimitMiddleware(BaseHTTPMiddleware):
    def __init__(self, app) -> None:
        super().__init__(app)
        self._lock = threading.Lock()
        self._buckets: Dict[str, Deque[float]] = {}
        self._last_prune: float = time.monotonic()

    async def dispatch(self, request: Request, call_next):
        settings = get_settings()
        if settings.environment.lower() == "testing":
            return await call_next(request)

        path = request.url.path
        # Only rate-limit API routes (never static SPA assets, docs, or health probes)
        if (
            not path.startswith(f"{settings.api_prefix}/")
            or path in (f"{settings.api_prefix}/health", f"{settings.api_prefix}/ready")
        ):
            return await call_next(request)

        client_ip = _extract_client_ip(request)
        is_auth = path.startswith(f"{settings.api_prefix}/auth/")
        limit = settings.auth_rate_limit_per_minute if is_auth else settings.rate_limit_per_minute
        bucket_key = f"{client_ip}:{'auth' if is_auth else 'api'}"
        now = time.monotonic()
        window_start = now - 60.0

        with self._lock:
            # Periodic cleanup prevents unbounded bucket growth on long-running servers
            if now - self._last_prune > 300.0:
                stale_keys = [k for k, v in self._buckets.items() if not v or v[-1] < window_start]
                for k in stale_keys:
                    self._buckets.pop(k, None)
                self._last_prune = now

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

        return await call_next(request)
