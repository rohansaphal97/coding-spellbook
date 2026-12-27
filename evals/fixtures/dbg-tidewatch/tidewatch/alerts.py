"""Threshold alerts.

The service keeps one AlertEngine per station for the life of the process and
calls evaluate() with each new batch of readings for that station.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import Iterable, Optional

from . import config


@dataclass(frozen=True)
class Alert:
    station: str
    metric: str
    level: str  # "warn" or "alarm"
    value: float
    threshold: float
    ts: datetime


class AlertEngine:
    def __init__(self, station_key: str, cfg: Optional[dict] = None):
        self.station = station_key
        self.cfg = cfg if cfg is not None else config.load()
        self._last_sent: dict[tuple[str, str], datetime] = {}

    def threshold(self, metric: str, level: str) -> float:
        return float(self.cfg["thresholds"][metric][level])

    def _level(self, metric: str, value: float) -> Optional[str]:
        levels = self.cfg["thresholds"].get(metric)
        if levels is None:
            return None
        if value >= levels["alarm"]:
            return "alarm"
        if value >= levels["warn"]:
            return "warn"
        return None

    def _quiet(self, ts: datetime, level: str) -> bool:
        return level == "warn" and ts.hour in self.cfg["quiet_hours"]

    def _repeat_blocked(self, metric: str, level: str, ts: datetime) -> bool:
        last = self._last_sent.get((metric, level))
        return last is not None and ts - last < timedelta(minutes=self.cfg["repeat_minutes"])

    def evaluate(self, readings: Iterable, fired: Optional[list] = None) -> list[Alert]:
        """Alerts for this batch of readings (oldest first). Pass `fired` to collect into a list."""
        if fired is None:
            fired = []
        if not self.cfg["enabled"]:
            return fired
        for r in sorted(readings, key=lambda r: r.ts):
            if r.station != self.station:
                continue
            level = self._level(r.metric, r.value)
            if level is None or self._quiet(r.ts, level) or self._repeat_blocked(r.metric, level, r.ts):
                continue
            self._last_sent[(r.metric, level)] = r.ts
            fired.append(Alert(self.station, r.metric, level, r.value, self.threshold(r.metric, level), r.ts))
        return fired


def engines_for(station_keys: Iterable[str], overrides_by_station: dict) -> dict[str, AlertEngine]:
    return {key: AlertEngine(key, config.for_station(key, overrides_by_station)) for key in station_keys}


def digest(alerts: Iterable[Alert]) -> str:
    """Plain-text digest for the operations e-mail."""
    lines = []
    for a in alerts:
        lines.append(f"[{a.level.upper()}] {a.station} {a.metric}={a.value:g} "
                     f"(threshold {a.threshold:g}) at {a.ts.strftime('%Y-%m-%d %H:%M')}Z")
    return "\n".join(lines) if lines else "no alerts"
