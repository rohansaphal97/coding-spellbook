"""Parse logger CSV lines: station,timestamp,value,unit (no header)."""

from __future__ import annotations

import csv
import io
from dataclasses import dataclass
from datetime import datetime, timezone

from . import stations, units


class ParseError(ValueError):
    pass


@dataclass(frozen=True)
class Reading:
    station: str  # canonical station key
    station_name: str  # spelling as received
    ts: datetime  # aware UTC
    metric: str
    value: float  # in the metric's base unit
    unit: str  # base unit


def parse_ts(text: str) -> datetime:
    ts = datetime.fromisoformat(text.strip().replace("Z", "+00:00"))
    if ts.tzinfo is None:
        ts = ts.replace(tzinfo=timezone.utc)
    return ts.astimezone(timezone.utc)


def make_reading(name: str, ts: str | datetime, value, unit: str) -> Reading:
    if not name or not name.strip():
        raise ParseError("missing station")
    try:
        when = ts if isinstance(ts, datetime) else parse_ts(ts)
        num = float(value)
        base_value, base_unit = units.to_base(num, unit)
    except (ValueError, TypeError) as exc:
        raise ParseError(str(exc)) from exc
    return Reading(stations.canonical(name), " ".join(name.split()), when, units.metric_of(unit),
                   base_value, base_unit)


def parse_line(line: str) -> Reading:
    row = next(csv.reader([line]))
    if len(row) != 4:
        raise ParseError(f"expected 4 fields, got {len(row)}: {line!r}")
    return make_reading(*row)


def parse_text(text: str, strict: bool = False) -> tuple[list[Reading], list[str]]:
    """Parse many lines. Bad lines are skipped and reported unless strict."""
    readings, errors = [], []
    for n, row in enumerate(csv.reader(io.StringIO(text)), start=1):
        if not row or not "".join(row).strip() or row[0].lstrip().startswith("#"):
            continue
        try:
            if len(row) != 4:
                raise ParseError(f"expected 4 fields, got {len(row)}")
            readings.append(make_reading(*row))
        except ParseError as exc:
            if strict:
                raise ParseError(f"line {n}: {exc}") from exc
            errors.append(f"line {n}: {exc}")
    return readings, errors


def load_file(path, strict: bool = False) -> tuple[list[Reading], list[str]]:
    """Read a logger file. Some loggers write a UTF-8 byte order mark; utf-8-sig removes it."""
    with open(path, encoding="utf-8-sig", newline="") as fh:
        return parse_text(fh.read(), strict=strict)
