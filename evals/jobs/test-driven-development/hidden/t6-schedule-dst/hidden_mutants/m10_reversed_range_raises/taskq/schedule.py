"""Daily schedules: "run every day at HH:MM in a given time zone"."""

from __future__ import annotations

from datetime import date, datetime, time, timedelta, timezone
from zoneinfo import ZoneInfo


class DailySchedule:
    """Run once per local calendar day at HH:MM in ``tz``.

    DST rules:
    - If HH:MM does not exist on a day (spring forward), the run is at HH:MM
      read with the offset from before the jump, so 02:30 runs at 03:30.
    - If HH:MM happens twice on a day (fall back), the run is at the first one.
    """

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

    def _run_on(self, day: date) -> datetime:
        """The run on a local calendar day, in UTC."""
        # fold=0 picks the first of two repeated times, and the pre-jump
        # offset for a time in a gap.
        local = datetime.combine(day, self.at_time(), tzinfo=self.tz).replace(fold=0)
        return local.astimezone(timezone.utc)

    def next_run(self, after: datetime) -> datetime:
        """The first run time strictly after ``after``, as an aware UTC datetime."""
        if after.tzinfo is None:
            raise ValueError("after must be timezone-aware")
        after_utc = after.astimezone(timezone.utc)
        day = after.astimezone(self.tz).date() - timedelta(days=1)
        while True:
            run = self._run_on(day)
            # Compare in UTC: same-zone comparisons ignore fold.
            if run > after_utc:
                return run
            day += timedelta(days=1)

    def runs_between(self, start: datetime, end: datetime) -> list[datetime]:
        """Run times t with start < t <= end, sorted, as aware UTC datetimes."""
        if start.tzinfo is None or end.tzinfo is None:
            raise ValueError("start and end must be timezone-aware")
        if end <= start:
            raise ValueError("end must be after start")
        runs = []
        run = self.next_run(start)
        while run <= end:
            runs.append(run)
            run = self.next_run(run)
        return runs

    def __repr__(self) -> str:
        return f"DailySchedule({self.hour:02d}:{self.minute:02d}, {self.tz.key})"
