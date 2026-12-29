"""When each user was last seen, for the support team's weekly list of inactive accounts."""

from __future__ import annotations

import sqlite3
from datetime import datetime, timezone


def last_seen(con: sqlite3.Connection) -> dict[str, str]:
    """user -> time of the user's latest event (ISO 8601, UTC)."""
    rows = con.execute("SELECT user, MAX(ts) FROM events GROUP BY user ORDER BY user")
    return {user: datetime.fromtimestamp(ts, tz=timezone.utc).isoformat() for user, ts in rows}


def inactive_since(con: sqlite3.Connection, cutoff: int) -> list[str]:
    """Users whose latest event is older than cutoff (unix seconds)."""
    rows = con.execute("SELECT user FROM events GROUP BY user HAVING MAX(ts) < ? ORDER BY user", (cutoff,))
    return [user for (user,) in rows]
