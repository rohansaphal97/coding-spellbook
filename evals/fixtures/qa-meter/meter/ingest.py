"""Read log files and store their events."""

from __future__ import annotations

import sqlite3
from collections.abc import Iterable
from pathlib import Path

from .db import insert_events
from .events import Event, ParseError, parse_line


def read_events(lines: Iterable[str], errors: list | None = None) -> list[Event]:
    """Parse lines. Blank lines and '#' comments are skipped. A bad line is added to errors as
    (line number, message) when a list is given; otherwise it raises ParseError."""
    out = []
    for n, line in enumerate(lines, 1):
        if not line.strip() or line.startswith("#"):
            continue
        try:
            out.append(parse_line(line))
        except ParseError as exc:
            if errors is None:
                raise
            errors.append((n, str(exc)))
    return out


def ingest_file(con: sqlite3.Connection, path: Path, errors: list | None = None) -> int:
    with open(path, encoding="utf-8") as fh:
        events = read_events(fh, errors)
    insert_events(con, events)
    return len(events)
