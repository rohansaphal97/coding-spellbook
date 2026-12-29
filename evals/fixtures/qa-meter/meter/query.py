"""Questions the support team asks about usage."""

from __future__ import annotations

import sqlite3


def count_by_kind(con: sqlite3.Connection, since: int) -> dict[str, int]:
    rows = con.execute("SELECT kind, COUNT(*) FROM events WHERE ts >= ? GROUP BY kind ORDER BY kind", (since,))
    return dict(rows.fetchall())


def top_users(con: sqlite3.Connection, since: int, limit: int = 10) -> list[tuple[str, int]]:
    rows = con.execute("SELECT user, COUNT(*) AS n FROM events WHERE ts >= ? GROUP BY user "
                       "ORDER BY n DESC, user LIMIT ?", (since, limit))
    return rows.fetchall()
