import time
from collections import defaultdict, deque


class RateLimiter:
    """Allows max_hits events per key within window_seconds (kept in memory)."""

    def __init__(self, max_hits, window_seconds):
        self.max_hits = max_hits
        self.window = window_seconds
        self.hits = defaultdict(deque)

    def _prune(self, key):
        q = self.hits[key]
        now = time.time()
        while q and now - q[0] > self.window:
            q.popleft()
        return q

    def is_blocked(self, key):
        return len(self._prune(key)) >= self.max_hits

    def record(self, key):
        self._prune(key).append(time.time())

    def reset(self, key):
        self.hits.pop(key, None)

    def retry_after_minutes(self, key):
        q = self._prune(key)
        if not q:
            return 0
        return max(1, int((self.window - (time.time() - q[0])) // 60) + 1)