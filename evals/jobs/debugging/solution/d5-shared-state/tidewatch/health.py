"""Station health for the status page.

The service keeps one HealthBoard for the life of the process and calls observe() for every new
reading. A station is "stale" when its newest reading is more than `max_silence_minutes` old,
"ok" otherwise, and "unknown" before its first reading (docs/quality.rst). Each station keeps its
own last RECENT_SIZE readings for the sparkline on the status page.
"""

from __future__ import annotations

from collections import deque
from datetime import datetime
from typing import Iterable, Optional

from .parse import Reading
from .stations import canonical

RECENT_SIZE = 50
DEFAULT_MAX_SILENCE_MINUTES = 30


class StationHealth:
    def __init__(self, key: str, name: str, recent: Optional[deque] = None):
        self.key = key
        self.name = name
        self.last_seen: Optional[datetime] = None
        self.recent = recent if recent is not None else deque(maxlen=RECENT_SIZE)

    def add(self, reading: Reading) -> None:
        if reading.station != self.key:
            raise ValueError(f"reading for {reading.station} given to {self.key}")
        self.recent.append(reading)
        if self.last_seen is None or reading.ts > self.last_seen:
            self.last_seen = reading.ts

    def silent_minutes(self, now: datetime) -> Optional[int]:
        """Whole minutes since the newest reading, or None before the first reading."""
        if self.last_seen is None:
            return None
        return int((now - self.last_seen).total_seconds() // 60)

    def status(self, now: datetime, max_silence_minutes: int = DEFAULT_MAX_SILENCE_MINUTES) -> str:
        silent = self.silent_minutes(now)
        if silent is None:
            return "unknown"
        return "stale" if silent > max_silence_minutes else "ok"


class HealthBoard:
    def __init__(self, stations: Iterable[str] = (), max_silence_minutes: int = DEFAULT_MAX_SILENCE_MINUTES):
        self.max_silence_minutes = max_silence_minutes
        self._stations: dict[str, StationHealth] = {}
        for name in stations:
            self._get(canonical(name), " ".join(name.split()))

    def _get(self, key: str, name: str) -> StationHealth:
        health = self._stations.get(key)
        if health is None:
            health = self._stations[key] = StationHealth(key, name)
        return health

    def observe(self, reading: Reading) -> None:
        self._get(reading.station, reading.station_name).add(reading)

    def observe_many(self, readings: Iterable[Reading]) -> None:
        for r in readings:
            self.observe(r)

    def station(self, name: str) -> StationHealth:
        return self._stations[canonical(name)]

    def statuses(self, now: datetime) -> dict[str, str]:
        """Station key -> "ok", "stale" or "unknown"."""
        return {key: h.status(now, self.max_silence_minutes) for key, h in sorted(self._stations.items())}

    def stale(self, now: datetime) -> list[str]:
        return [key for key, status in self.statuses(now).items() if status == "stale"]
