"""Small in-memory sliding-window rate limiter (no external dependencies).
Per backend process only: counters reset on restart and are not shared between workers."""
import threading
import time
from collections import deque


class SlidingWindowLimiter:
    def __init__(self, limit: int, window_seconds: float, clock=time.monotonic):
        self.limit, self.window, self.clock = limit, window_seconds, clock
        self._hits: dict[str, deque] = {}
        self._lock = threading.Lock()

    def _prune(self, key: str, now: float) -> deque:
        q = self._hits.setdefault(key, deque())
        while q and now - q[0] >= self.window:
            q.popleft()
        if not q:
            self._hits.pop(key, None)
            return deque()
        return q

    def retry_after(self, key: str) -> int:
        """Seconds until a new hit is allowed (0 if allowed now). Does not record anything."""
        with self._lock:
            now = self.clock()
            q = self._prune(key, now)
            if len(q) < self.limit:
                return 0
            return max(1, int(self.window - (now - q[0])) + 1)

    def add(self, key: str) -> None:
        with self._lock:
            now = self.clock()
            self._prune(key, now)
            self._hits.setdefault(key, deque()).append(now)
            if len(self._hits) > 10000:  # bound memory under key-spraying
                for k in list(self._hits)[:5000]:
                    self._prune(k, now)

    def hit(self, key: str) -> int:
        """Record a hit unless over the limit. Returns 0 if allowed, else retry-after seconds."""
        wait = self.retry_after(key)
        if wait == 0:
            self.add(key)
        return wait

    def reset(self, key: str) -> None:
        with self._lock:
            self._hits.pop(key, None)
