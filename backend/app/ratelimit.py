"""Failed sign-in attempts per email address, kept in memory.

CryptoEdge runs a single API process (SQLite has one writer), so a process-local counter is
enough. After `max_failures` failed attempts within `window_seconds`, sign-in for that address
answers 429 until the oldest failure leaves the window. A successful sign-in clears the count.
"""

import threading
import time
from collections import deque
from collections.abc import Callable

MAX_TRACKED_ADDRESSES = 50_000


class FailureLimiter:
    def __init__(self, max_failures: int, window_seconds: float, clock: Callable[[], float] = time.monotonic):
        self.max_failures = max_failures
        self.window_seconds = window_seconds
        self._clock = clock
        self._failures: dict[str, deque[float]] = {}
        self._lock = threading.Lock()

    def _recent(self, key: str, now: float) -> deque[float]:
        failures = self._failures.get(key, deque())
        while failures and now - failures[0] >= self.window_seconds:
            failures.popleft()
        return failures

    def retry_after(self, key: str) -> float | None:
        """Seconds until `key` may try again, or None if it is not blocked."""
        with self._lock:
            now = self._clock()
            failures = self._recent(key, now)
            if len(failures) < self.max_failures:
                return None
            return self.window_seconds - (now - failures[0])

    def record_failure(self, key: str) -> None:
        with self._lock:
            now = self._clock()
            if len(self._failures) >= MAX_TRACKED_ADDRESSES:
                self._failures = {k: v for k, v in self._failures.items() if self._recent(k, now)}
            failures = self._recent(key, now)
            failures.append(now)
            self._failures[key] = failures

    def reset(self, key: str) -> None:
        with self._lock:
            self._failures.pop(key, None)
