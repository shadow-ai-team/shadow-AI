"""Day 6: simple rate limit - at most N requests per device per minute (default 60).

Kept in memory: fine for one backend process in a demo. A real deployment with
several servers would keep the counters in a shared store such as Redis.
"""
import os
import time
from collections import defaultdict, deque

WINDOW_SECONDS = 60


class RateLimiter:
    def __init__(self) -> None:
        self.hits: dict[str, deque] = defaultdict(deque)

    @property
    def limit(self) -> int:
        return int(os.getenv("RATE_LIMIT_PER_MIN", "60"))

    def allow(self, key: str) -> bool:
        now = time.monotonic()
        q = self.hits[key]
        while q and now - q[0] > WINDOW_SECONDS:
            q.popleft()
        if len(q) >= self.limit:
            return False
        q.append(now)
        return True

    def reset(self) -> None:
        self.hits.clear()


limiter = RateLimiter()
