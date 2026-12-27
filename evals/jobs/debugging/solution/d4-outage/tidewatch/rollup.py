"""Daily rollups per station and metric, for the long-term archive and the charts.

A day is a UTC calendar day. A rollup has the count, min, max and mean of that day's readings.
There is exactly one rollup per (station key, metric, day); see docs/quality.rst.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from itertools import groupby
from typing import Iterable

from .parse import Reading


@dataclass(frozen=True)
class DailyRollup:
    station: str  # station key
    metric: str
    day: date
    count: int
    min: float
    max: float
    mean: float


def _day_key(r: Reading) -> tuple:
    return (r.station, r.metric, r.ts.date())


def daily(readings: Iterable[Reading]) -> list[DailyRollup]:
    """One rollup per (station key, metric, UTC day), sorted by station, metric and day."""
    out = []
    for (station, metric, day), group in groupby(sorted(readings, key=_day_key), key=_day_key):
        values = [r.value for r in group]
        out.append(DailyRollup(station, metric, day, len(values), min(values), max(values),
                               round(sum(values) / len(values), 3)))
    return out


def by_key(rollups: Iterable[DailyRollup]) -> dict[tuple, DailyRollup]:
    """(station, metric, day) -> rollup. Raises ValueError if a key appears twice."""
    out: dict[tuple, DailyRollup] = {}
    for r in rollups:
        key = (r.station, r.metric, r.day)
        if key in out:
            raise ValueError(f"two rollups for {key}")
        out[key] = r
    return out


def format_rollups(rollups: Iterable[DailyRollup]) -> str:
    lines = [f"{'station':<20} {'metric':<12} {'day':<10} {'count':>6} {'mean':>8}"]
    for r in rollups:
        lines.append(f"{r.station:<20} {r.metric:<12} {r.day.isoformat():<10} {r.count:>6} {r.mean:>8.2f}")
    return "\n".join(lines)
