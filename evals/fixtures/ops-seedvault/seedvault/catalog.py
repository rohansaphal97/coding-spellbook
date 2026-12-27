"""The catalog of seed varieties, in SQLite."""

from __future__ import annotations

import argparse
import sqlite3
import sys
from pathlib import Path

SCHEMA = """
CREATE TABLE varieties (
    id INTEGER PRIMARY KEY,
    name TEXT NOT NULL UNIQUE,
    crop TEXT NOT NULL,
    packets INTEGER NOT NULL DEFAULT 0 CHECK (packets >= 0)
);
"""

SAMPLE = [("Crimson Lantern", "tomato", 14), ("Blue Heron", "bean", 30),
          ("Fernhill Gold", "squash", 6), ("Little Owl", "pea", 0)]


class Catalog:
    def __init__(self, path: str):
        self.path = path

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(f"file:{self.path}?mode=rw", uri=True, timeout=2)
        conn.row_factory = sqlite3.Row
        return conn

    def ping(self) -> None:
        """Raise sqlite3.Error if the catalog cannot be read."""
        with self._connect() as conn:
            conn.execute("SELECT 1 FROM varieties LIMIT 1").fetchall()

    def list_varieties(self, crop: str | None = None) -> list[dict]:
        sql, args = "SELECT * FROM varieties", ()
        if crop:
            sql, args = sql + " WHERE crop = ?", (crop,)
        with self._connect() as conn:
            return [dict(r) for r in conn.execute(sql + " ORDER BY name", args)]

    def get(self, variety_id: int) -> dict | None:
        with self._connect() as conn:
            row = conn.execute("SELECT * FROM varieties WHERE id = ?", (variety_id,)).fetchone()
        return dict(row) if row else None

    def take_packet(self, variety_id: int) -> int:
        """Lend one packet. Returns the packets left; raises ValueError when none are left."""
        with self._connect() as conn:
            cur = conn.execute("UPDATE varieties SET packets = packets - 1 WHERE id = ? AND packets > 0",
                               (variety_id,))
            if cur.rowcount == 0:
                raise ValueError("no packets left")
            return conn.execute("SELECT packets FROM varieties WHERE id = ?", (variety_id,)).fetchone()[0]


def create_db(path: str) -> None:
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    Path(path).unlink(missing_ok=True)
    conn = sqlite3.connect(path)
    with conn:
        conn.executescript(SCHEMA)
        conn.executemany("INSERT INTO varieties (name, crop, packets) VALUES (?, ?, ?)", SAMPLE)
    conn.close()


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="seedvault.catalog")
    ap.add_argument("--init", metavar="PATH", required=True)
    create_db(ap.parse_args(argv).init)
    return 0


if __name__ == "__main__":
    sys.exit(main())
