"""In-process sliding-window rate limits — free, no Redis."""

from __future__ import annotations

import time
from collections import defaultdict, deque
from threading import Lock

from fastapi import HTTPException

_lock = Lock()
_buckets: dict[str, deque[float]] = defaultdict(deque)

# Conservative free-tier friendly defaults
LIMITS: dict[str, tuple[int, float]] = {
    "upload": (20, 3600.0),
    "chat": (60, 3600.0),
    "edit": (30, 3600.0),
    "compare": (40, 3600.0),
    "mcp": (60, 3600.0),
}


def check_rate_limit(owner_sub: str, action: str) -> None:
    limit, window = LIMITS.get(action, (100, 3600.0))
    key = f"{owner_sub}:{action}"
    now = time.monotonic()
    with _lock:
        q = _buckets[key]
        while q and now - q[0] > window:
            q.popleft()
        if len(q) >= limit:
            raise HTTPException(
                status_code=429,
                detail=f"Слишком много запросов ({action}). Подождите и попробуйте снова.",
            )
        q.append(now)
