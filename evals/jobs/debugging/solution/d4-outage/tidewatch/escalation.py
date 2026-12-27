"""On-call escalation for alarms.

The service keeps one Escalator per station for the life of the process and passes it every alert
of that station. An "alarm" opens a page for its metric (a "warn" never pages). While the page is
not acknowledged, it moves one step up the on-call chain every `escalate_after_minutes`:
primary, then secondary, then manager (and stays there). ack(metric) acknowledges the open page of
that metric at this station only. A new alarm after an ack opens a new page. See docs/quality.rst.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from typing import Iterable, Optional

CHAIN = ("primary", "secondary", "manager")
DEFAULT_ESCALATE_AFTER_MINUTES = 15


@dataclass
class Page:
    metric: str
    opened_at: datetime
    value: float


class Escalator:
    def __init__(self, station: str, chain: Iterable[str] = CHAIN,
                 escalate_after_minutes: int = DEFAULT_ESCALATE_AFTER_MINUTES):
        self.station = station
        self.chain = tuple(chain)
        if not self.chain:
            raise ValueError("the on-call chain is empty")
        self.escalate_after_minutes = escalate_after_minutes
        self._pages: dict[str, Page] = {}
        self._acked: set[str] = set()

    def notify(self, alert) -> Optional[Page]:
        """Open a page for an alarm of this station, unless one is already open for the metric."""
        if alert.level != "alarm" or alert.station != self.station:
            return None
        if alert.metric in self._pages and alert.metric not in self._acked:
            return self._pages[alert.metric]
        page = self._pages[alert.metric] = Page(alert.metric, alert.ts, alert.value)
        self._acked.discard(alert.metric)
        return page

    def notify_all(self, alerts: Iterable) -> None:
        for a in alerts:
            self.notify(a)

    def ack(self, metric: str) -> bool:
        """Acknowledge the open page of `metric`. Returns False when there is none."""
        if metric not in self._pages or metric in self._acked:
            return False
        self._acked.add(metric)
        return True

    def minutes_open(self, page: Page, now: datetime) -> int:
        return int((now - page.opened_at).total_seconds() // 60)

    def level(self, metric: str, now: datetime) -> Optional[str]:
        """Who is paged now for `metric`, or None when no page is open (or it is acknowledged)."""
        page = self._pages.get(metric)
        if page is None or metric in self._acked:
            return None
        steps = max(self.minutes_open(page, now), 0) // self.escalate_after_minutes
        return self.chain[min(steps, len(self.chain) - 1)]

    def pending(self, now: datetime) -> list[tuple[str, str]]:
        """(metric, level) of every open, unacknowledged page, by metric."""
        out = []
        for metric in sorted(self._pages):
            level = self.level(metric, now)
            if level is not None:
                out.append((metric, level))
        return out
