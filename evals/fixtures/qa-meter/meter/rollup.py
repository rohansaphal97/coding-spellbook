"""Hourly and daily numbers for the dashboard. Times are unix seconds, UTC."""

from __future__ import annotations

import sqlite3
from collections.abc import Iterable

from .events import Event

HOUR = 3600
DAY = 86400


def bucket(ts: int, size: int) -> int:
    """Start of the bucket of `size` seconds that holds ts."""
    return ts - ts % size


def counts(events: Iterable[Event], size: int = HOUR) -> dict[tuple[int, str], int]:
    """Number of events per (bucket start, kind)."""
    out: dict[tuple[int, str], int] = {}
    for e in events:
        key = (bucket(e.ts, size), e.kind)
        out[key] = out.get(key, 0) + 1
    return out


def daily_active_users(con: sqlite3.Connection, since: int) -> dict[int, int]:
    """Distinct users per UTC day, for days that start at or after `since`."""
    rows = con.execute("SELECT ts, user FROM events WHERE ts >= ?", (since,))
    days: dict[int, set[str]] = {}
    for ts, user in rows:
        days.setdefault(bucket(ts, DAY), set()).add(user)
    return {day: len(users) for day, users in sorted(days.items())}
