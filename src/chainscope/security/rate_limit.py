import time
from collections import defaultdict

from fastapi import HTTPException, Request, status


class InMemoryRateLimiter:
    def __init__(self, max_requests: int, window_seconds: float) -> None:
        self._max_requests = max_requests
        self._window_seconds = window_seconds
        self._hits: dict[str, list[float]] = defaultdict(list)

    def check(self, key: str) -> None:
        now = time.monotonic()
        window_start = now - self._window_seconds
        hits = self._hits[key]
        while hits and hits[0] < window_start:
            hits.pop(0)
        if len(hits) >= self._max_requests:
            raise HTTPException(status.HTTP_429_TOO_MANY_REQUESTS, "rate limit exceeded")
        hits.append(now)


auth_rate_limiter = InMemoryRateLimiter(max_requests=10, window_seconds=60.0)
graph_rate_limiter = InMemoryRateLimiter(max_requests=30, window_seconds=60.0)


def enforce_auth_rate_limit(request: Request) -> None:
    client_host = request.client.host if request.client else "unknown"
    auth_rate_limiter.check(client_host)


def enforce_graph_rate_limit(request: Request) -> None:
    client_host = request.client.host if request.client else "unknown"
    graph_rate_limiter.check(client_host)
