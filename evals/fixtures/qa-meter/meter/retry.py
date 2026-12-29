"""Retry a database write when SQLite says the database is locked."""

from __future__ import annotations

import functools
import random
import sqlite3
import time


def with_retry(attempts: int = 4, base_delay: float = 0.05):
    def decorate(fn):
        @functools.wraps(fn)
        def wrapper(*args, **kwargs):
            for n in range(attempts):
                try:
                    return fn(*args, **kwargs)
                except sqlite3.OperationalError as exc:
                    if "locked" not in str(exc) or n == attempts - 1:
                        raise
                    # Jitter, so that two writers do not retry at the same moment again.
                    time.sleep(base_delay * 2 ** n + random.uniform(0, base_delay))
        return wrapper
    return decorate
