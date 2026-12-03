"""Sliding-window in-memory rate limiting middleware for API protection."""

from collections import defaultdict, deque
import threading
import time
from typing import Callable

from fastapi import Request, Response, status
from fastapi.responses import JSONResponse
from starlette.middleware.base import BaseHTTPMiddleware

_MUTATION_PATH_KEYWORDS = ("/agent/research", "/reviews/", "/generate")


class RateLimitMiddleware(BaseHTTPMiddleware):
    """Enforce bounded per-client request rates with separate stricter quotas for expensive mutations."""

    def __init__(
        self,
        app: object,
        *,
        requests_per_minute: int = 120,
        mutation_rpm: int = 30,
        exempt_paths: tuple[str, ...] = ("/api/v1/health", "/api/v1/health/db", "/docs", "/openapi.json"),
    ) -> None:
        super().__init__(app)  # type: ignore[arg-type]
        self._rpm = max(1, requests_per_minute)
        self._mutation_rpm = max(1, mutation_rpm)
        self._exempt_paths = set(exempt_paths)
        self._lock = threading.Lock()
        self._buckets: dict[str, deque[float]] = defaultdict(deque)

    async def dispatch(self, request: Request, call_next: Callable[[Request], Response]) -> Response:
        path = request.url.path
        if path in self._exempt_paths or request.method == "OPTIONS":
            return await call_next(request)  # type: ignore[misc]

        client_ip = request.client.host if request.client else "unknown"
        is_mutation = request.method in {"POST", "PUT", "PATCH", "DELETE"} and any(
            kw in path for kw in _MUTATION_PATH_KEYWORDS
        )
        limit = self._mutation_rpm if is_mutation else self._rpm
        bucket_key = f"{client_ip}:{'mutation' if is_mutation else 'read'}"

        now = time.monotonic()
        window_start = now - 60.0
        with self._lock:
            timestamps = self._buckets[bucket_key]
            while timestamps and timestamps[0] <= window_start:
                timestamps.popleft()
            if len(timestamps) >= limit:
                retry_after = max(1, int(60 - (now - timestamps[0])))
                return JSONResponse(
                    status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                    headers={"Retry-After": str(retry_after)},
                    content={
                        "error": {
                            "code": "rate_limit_exceeded",
                            "message": "Too many requests. Please wait before retrying.",
                            "details": {"retry_after_seconds": retry_after},
                        }
                    },
                )
            timestamps.append(now)

        return await call_next(request)  # type: ignore[misc]
