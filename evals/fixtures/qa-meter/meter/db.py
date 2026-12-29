"""SQLite storage. Exact duplicate events are ignored, so ingesting a file twice is safe."""

from __future__ import annotations

import sqlite3
from collections.abc import Iterable

from .events import Event
from .retry import with_retry

SCHEMA = """
CREATE TABLE IF NOT EXISTS events (
    ts INTEGER NOT NULL,
    user TEXT NOT NULL,
    kind TEXT NOT NULL,
    attrs TEXT NOT NULL,
    UNIQUE (ts, user, kind, attrs)
);
CREATE INDEX IF NOT EXISTS events_ts ON events (ts);
"""


def connect(path: str = ":memory:") -> sqlite3.Connection:
    con = sqlite3.connect(path, timeout=5)
    con.executescript(SCHEMA)
    return con


def encode_attrs(attrs: tuple[tuple[str, str], ...]) -> str:
    return " ".join(f"{k}={v}" for k, v in attrs)


@with_retry()
def insert_events(con: sqlite3.Connection, events: Iterable[Event]) -> None:
    """Insert all events in one transaction."""
    rows = [(e.ts, e.user, e.kind, encode_attrs(e.attrs)) for e in events]
    with con:
        con.executemany("INSERT OR IGNORE INTO events VALUES (?, ?, ?, ?)", rows)
