"""Data-quality checks: gaps and coverage of each station's series.

Every station sends one reading per metric every `step_minutes` (10 by default). Loggers drift a
little, so a delay of up to `tolerance_minutes` is not a gap. The rules are in docs/quality.rst.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from itertools import groupby
from typing import Iterable

from .parse import Reading

DEFAULT_STEP_MINUTES = 10
DEFAULT_TOLERANCE_MINUTES = 2


@dataclass(frozen=True)
class Gap:
    station: str  # station key
    metric: str
    after: datetime  # last reading before the gap
    until: datetime  # first reading after the gap
    missing: int  # expected readings that did not arrive

    @property
    def minutes(self) -> float:
        return (self.until - self.after).total_seconds() / 60


def _series_key(r: Reading) -> tuple[str, str]:
    return (r.station, r.metric)


def series_by_station(readings: Iterable[Reading]) -> dict[tuple[str, str], list[Reading]]:
    """Readings grouped by (station key, metric), each group oldest first."""
    ordered = sorted(readings, key=lambda r: (r.station, r.metric, r.ts))
    return {key: list(group) for key, group in groupby(ordered, key=_series_key)}


def find_gaps(readings: Iterable[Reading], step_minutes: int = DEFAULT_STEP_MINUTES,
              tolerance_minutes: int = DEFAULT_TOLERANCE_MINUTES) -> list[Gap]:
    """Every gap in every series, sorted by station, metric and time."""
    if step_minutes <= 0:
        raise ValueError("step_minutes must be positive")
    out: list[Gap] = []
    for (station, metric), rows in sorted(series_by_station(readings).items()):
        for prev, cur in zip(rows, rows[1:]):
            minutes = (cur.ts - prev.ts).total_seconds() / 60
            if minutes > step_minutes + tolerance_minutes:
                missing = max(round(minutes / step_minutes) - 1, 1)
                out.append(Gap(station, metric, prev.ts, cur.ts, missing))
    return out


def coverage(readings: Iterable[Reading], start: datetime, end: datetime,
             step_minutes: int = DEFAULT_STEP_MINUTES) -> dict[tuple[str, str], float]:
    """Share (0..1) of the expected readings in [start, end) that arrived, per (station key, metric).
    Duplicate timestamps count once."""
    expected = (end - start).total_seconds() / 60 / step_minutes
    if expected <= 0:
        raise ValueError("end must be after start")
    out = {}
    for key, rows in series_by_station(r for r in readings if start <= r.ts < end).items():
        out[key] = round(min(len({r.ts for r in rows}) / expected, 1.0), 4)
    return out
