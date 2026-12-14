"""A per-client limit on the endpoints that spend Gemini quota.

Counts live in memory, so this holds for one process. That matches the single
free-tier instance this is built for.
"""

import time
from collections import defaultdict, deque

from fastapi import HTTPException, Request

from jobsense.config import get_settings

WINDOW_SECONDS = 60

_calls: dict[str, deque[float]] = defaultdict(deque)


def client_address(request: Request) -> str:
    # Behind a host's proxy, uvicorn's --proxy-headers puts the real address here.
    return request.client.host if request.client else "unknown"


def llm_rate_limit(request: Request) -> None:
    limit = get_settings().llm_requests_per_minute
    if limit <= 0:
        return
    now = time.monotonic()
    calls = _calls[client_address(request)]
    while calls and now - calls[0] >= WINDOW_SECONDS:
        calls.popleft()
    if len(calls) >= limit:
        retry_after = int(WINDOW_SECONDS - (now - calls[0])) + 1
        raise HTTPException(
            429, "too many requests, slow down", headers={"Retry-After": str(retry_after)}
        )
    calls.append(now)


def reset() -> None:
    _calls.clear()
