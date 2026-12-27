"""Retry a call with exponential backoff."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Callable

from .clock import Clock, SystemClock


@dataclass(frozen=True)
class RetryPolicy:
    attempts: int = 3
    base_delay: float = 0.5
    factor: float = 2.0
    max_delay: float = 30.0
    retry_on: tuple[type[BaseException], ...] = (Exception,)

    def __post_init__(self) -> None:
        if self.attempts < 1:
            raise ValueError("attempts must be 1 or more")
        if self.base_delay < 0 or self.max_delay < 0:
            raise ValueError("delays must not be negative")

    def delay(self, attempt: int) -> float:
        """Delay before retry number ``attempt`` (1 = first retry)."""
        return min(self.max_delay, self.base_delay * self.factor ** (attempt - 1))


def retry_call(func: Callable[[], Any], policy: RetryPolicy = RetryPolicy(),
               clock: Clock | None = None) -> Any:
    """Call func until it succeeds or the attempts run out.

    Re-raises the last error when every attempt fails. Errors that are not in
    ``policy.retry_on`` are raised at once.
    """
    clock = clock or SystemClock()
    for attempt in range(1, policy.attempts + 1):
        try:
            return func()
        except policy.retry_on:
            if attempt == policy.attempts:
                raise
            clock.sleep(policy.delay(attempt))
    raise AssertionError("unreachable")
