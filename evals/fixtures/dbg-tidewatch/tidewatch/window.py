"""Fixed time buckets (for charts)."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from typing import Iterable


def bucket_start(ts: datetime, minutes: int) -> datetime:
    if minutes <= 0 or (24 * 60) % minutes:
        raise ValueError("minutes must divide a day")
    day = ts.astimezone(timezone.utc).replace(hour=0, minute=0, second=0, microsecond=0)
    offset = int((ts - day).total_seconds() // 60) // minutes * minutes
    return day + timedelta(minutes=offset)


def bucket_means(readings: Iterable, minutes: int) -> list[tuple[datetime, float, int]]:
    """(bucket start, mean value, count) for each non-empty bucket, oldest first."""
    sums: dict[datetime, list[float]] = {}
    for r in readings:
        sums.setdefault(bucket_start(r.ts, minutes), []).append(r.value)
    return [(start, round(sum(vals) / len(vals), 3), len(vals)) for start, vals in sorted(sums.items())]
