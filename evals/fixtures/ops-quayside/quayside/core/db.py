"""The berth readings table, in SQLite."""

from __future__ import annotations

import sqlite3

SCHEMA = """
CREATE TABLE IF NOT EXISTS readings (
    berth TEXT NOT NULL,
    t TEXT NOT NULL,
    occupied INTEGER NOT NULL CHECK (occupied IN (0, 1)),
    PRIMARY KEY (berth, t)
);
"""


def connect(path: str) -> sqlite3.Connection:
    conn = sqlite3.connect(path, timeout=2)
    conn.row_factory = sqlite3.Row
    return conn


def init_db(path: str) -> None:
    with connect(path) as conn:
        conn.executescript(SCHEMA)


def upsert(conn: sqlite3.Connection, berth: str, t: str, occupied: bool) -> None:
    conn.execute("INSERT INTO readings (berth, t, occupied) VALUES (?, ?, ?) "
                 "ON CONFLICT (berth, t) DO UPDATE SET occupied = excluded.occupied",
                 (berth, t, 1 if occupied else 0))
