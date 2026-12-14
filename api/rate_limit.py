"""In-memory sliding-window limiters (one API process; see ADR-2 in docs/ARCHITECTURE.md)."""

import math
import threading
import time
from collections import defaultdict, deque


class SlidingWindowLimiter:
    def __init__(self, limit: int, window_seconds: float):
        self.limit = limit
        self.window = window_seconds
        self._events: dict[str, deque[float]] = defaultdict(deque)
        self._lock = threading.Lock()

    def _prune(self, key: str, now: float) -> deque[float]:
        events = self._events[key]
        while events and now - events[0] >= self.window:
            events.popleft()
        if not events:
            self._events.pop(key, None)
            events = self._events[key]
        return events

    def retry_after(self, key: str) -> int:
        """Seconds until the next attempt is allowed; 0 if it is allowed now."""
        with self._lock:
            now = time.monotonic()
            events = self._prune(key, now)
            if len(events) < self.limit:
                return 0
            return max(1, math.ceil(self.window - (now - events[0])))

    def hit(self, key: str) -> None:
        with self._lock:
            now = time.monotonic()
            self._prune(key, now).append(now)

    def check_and_hit(self, key: str) -> int:
        """Counts the attempt if it is allowed; otherwise returns Retry-After seconds."""
        with self._lock:
            now = time.monotonic()
            events = self._prune(key, now)
            if len(events) >= self.limit:
                return max(1, math.ceil(self.window - (now - events[0])))
            events.append(now)
            return 0

    def reset(self, key: str) -> None:
        with self._lock:
            self._events.pop(key, None)


# SEC-03: at most 5 failed sign-ins per 15 minutes per e-mail.
login_failures = SlidingWindowLimiter(limit=5, window_seconds=15 * 60)
ai_requests = SlidingWindowLimiter(limit=10, window_seconds=60)
