"""Daily schedules: "run every day at HH:MM in a given time zone"."""

from __future__ import annotations

from datetime import datetime, time, timedelta, timezone
from zoneinfo import ZoneInfo


class DailySchedule:
    def __init__(self, hour: int, minute: int, tz: str) -> None:
        if not 0 <= hour <= 23:
            raise ValueError("hour must be 0..23")
        if not 0 <= minute <= 59:
            raise ValueError("minute must be 0..59")
        self.hour = hour
        self.minute = minute
        self.tz = ZoneInfo(tz)

    def at_time(self) -> time:
        return time(self.hour, self.minute)

    def next_run(self, after: datetime) -> datetime:
        """The first run time after ``after``, as an aware datetime in UTC."""
        if after.tzinfo is None:
            raise ValueError("after must be timezone-aware")
        local = after.astimezone(self.tz)
        candidate = local.replace(hour=self.hour, minute=self.minute,
                                  second=0, microsecond=0)
        if candidate < local:
            candidate = candidate + timedelta(days=1)
        return candidate.astimezone(timezone.utc)

    def __repr__(self) -> str:
        return f"DailySchedule({self.hour:02d}:{self.minute:02d}, {self.tz.key})"
