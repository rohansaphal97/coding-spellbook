"""A sliding-window rate limiter.

``SlidingWindowLimiter(limit=3, window=10.0)`` lets each key make at most 3
calls in any 10-second window.
"""

from __future__ import annotations

from collections import deque

from .clock import Clock, SystemClock


class SlidingWindowLimiter:
    def __init__(self, limit: int, window: float, clock: Clock | None = None) -> None:
        if limit < 1:
            raise ValueError("limit must be 1 or more")
        if window <= 0:
            raise ValueError("window must be positive")
        self.limit = limit
        self.window = float(window)
        self.clock = clock or SystemClock()
        self._calls: dict[str, deque[float]] = {}

    def _prune(self, calls: deque[float], now: float) -> None:
        while calls and calls[0] < now - self.window:
            calls.popleft()

    def allow(self, key: str) -> bool:
        """Record a call for key and say whether it may go ahead."""
        now = self.clock.now()
        calls = self._calls.setdefault(key, deque())
        self._prune(calls, now)
        calls.append(now)
        return len(calls) <= self.limit

    def remaining(self, key: str) -> int:
        """Calls that key can still make in the current window."""
        now = self.clock.now()
        calls = self._calls.get(key)
        if not calls:
            return self.limit
        self._prune(calls, now)
        return max(0, self.limit - len(calls))

    def reset(self, key: str) -> None:
        self._calls.pop(key, None)
