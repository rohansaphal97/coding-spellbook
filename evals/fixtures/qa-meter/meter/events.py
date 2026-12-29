"""One usage event per log line: '<unix seconds> <user> <kind> [key=value ...]'."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Event:
    ts: int  # unix time, seconds, UTC
    user: str
    kind: str
    attrs: tuple[tuple[str, str], ...] = ()


class ParseError(ValueError):
    pass


def parse_line(line: str) -> Event:
    parts = line.split()
    if len(parts) < 3:
        raise ParseError(f"too few fields: {line!r}")
    try:
        ts = int(parts[0])
    except ValueError as exc:
        raise ParseError(f"bad time: {line!r}") from exc
    attrs = []
    for part in parts[3:]:
        key, sep, value = part.partition("=")
        if not sep or not key:
            raise ParseError(f"bad attribute {part!r}: {line!r}")
        attrs.append((key, value))
    return Event(ts, parts[1], parts[2], tuple(sorted(attrs)))
