"""In-memory reading store, ordered by time.

Stations report on a fixed schedule, so many readings share one timestamp. Each
reading gets a sequence number when it is added; (ts, seq) is unique and is the
sort key and the page cursor.
"""

from __future__ import annotations

import bisect
from datetime import datetime
from typing import Iterable, Optional

from .parse import Reading
from .stations import canonical

Key = tuple  # (ts, seq)


class ReadingStore:
    def __init__(self) -> None:
        self._keys: list[Key] = []
        self._rows: list[Reading] = []
        self._next_seq = 0

    def add(self, reading: Reading) -> Key:
        key = (reading.ts, self._next_seq)
        self._next_seq += 1
        idx = bisect.bisect_right(self._keys, key)
        self._keys.insert(idx, key)
        self._rows.insert(idx, reading)
        return key

    def add_many(self, readings: Iterable[Reading]) -> int:
        n = 0
        for r in readings:
            self.add(r)
            n += 1
        return n

    def count(self, station: Optional[str] = None) -> int:
        if station is None:
            return len(self._rows)
        key = canonical(station)
        return sum(1 for r in self._rows if r.station == key)

    def query(self, station: Optional[str] = None, start: Optional[datetime] = None,
              end: Optional[datetime] = None, metric: Optional[str] = None) -> list[Reading]:
        """Readings with start <= ts < end, oldest first."""
        key = canonical(station) if station is not None else None
        out = []
        for r in self._rows:
            if start is not None and r.ts < start:
                continue
            if end is not None and r.ts >= end:
                break
            if key is not None and r.station != key:
                continue
            if metric is not None and r.metric != metric:
                continue
            out.append(r)
        return out

    def page(self, limit: int, after: Optional[Key] = None,
             station: Optional[str] = None) -> tuple[list[Reading], Optional[Key]]:
        """Up to `limit` readings after the cursor `after`, and the cursor for the next page
        (None when there are no more readings)."""
        if limit <= 0:
            raise ValueError("limit must be positive")
        key = canonical(station) if station is not None else None
        start = 0 if after is None else bisect.bisect_right(self._keys, after)
        out: list[Reading] = []
        last: Optional[Key] = None
        for idx in range(start, len(self._rows)):
            r = self._rows[idx]
            if key is not None and r.station != key:
                continue
            out.append(r)
            last = self._keys[idx]
            if len(out) == limit:
                break
        has_more = last is not None and len(out) == limit and self._any_after(last, key)
        return out, (last if has_more else None)

    def _any_after(self, cursor: Key, station_key: Optional[str]) -> bool:
        for idx in range(bisect.bisect_right(self._keys, cursor), len(self._rows)):
            if station_key is None or self._rows[idx].station == station_key:
                return True
        return False
