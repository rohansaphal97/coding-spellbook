"""The warehouse calendar: which days the warehouse ships. The rules are in docs/calendar.rst."""

from __future__ import annotations

from datetime import date, datetime, time, timedelta
from typing import Iterable

ONE_DAY = timedelta(days=1)


class BusinessCalendar:
    """Business days of one warehouse.

    ``weekend`` holds the weekday numbers (Monday = 0 ... Sunday = 6) on which the warehouse
    is closed. ``holidays`` are closing dates. With ``observe=True`` a holiday that falls on a
    weekend day is moved: to the business day before it when it is on the first weekend day,
    and to the business day after it otherwise (see docs/calendar.rst, "Observed holidays").
    """

    def __init__(self, holidays: Iterable[date] = (), weekend: Iterable[int] = (5, 6),
                 observe: bool = True) -> None:
        self.weekend = frozenset(weekend)
        if not self.weekend <= set(range(7)):
            raise ValueError("weekend days must be 0..6")
        if len(self.weekend) == 7:
            raise ValueError("a warehouse needs at least one working weekday")
        given = set()
        for day in holidays:
            if not isinstance(day, date):
                raise TypeError("holidays must be dates")
            given.add(day)
        self.given_holidays = frozenset(given)
        self.holidays = frozenset(self._observed(given) if observe else given)

    def _observed(self, given: set[date]) -> set[date]:
        out = set()
        # The first weekend day is the one whose previous weekday is a working day.
        first_weekend_day = next((wd for wd in sorted(self.weekend) if (wd - 1) % 7 not in self.weekend),
                                 None)
        for day in sorted(given):
            if day.weekday() not in self.weekend:
                out.add(day)
                continue
            step = -ONE_DAY if day.weekday() == first_weekend_day else ONE_DAY
            moved = day + step
            while moved.weekday() in self.weekend or moved in out or moved in given:
                moved += step
            out.add(moved)
        return out

    def is_business_day(self, day: date) -> bool:
        return day.weekday() not in self.weekend and day not in self.holidays

    def next_business_day(self, day: date) -> date:
        """The first business day on or after ``day``."""
        while not self.is_business_day(day):
            day += ONE_DAY
        return day

    def previous_business_day(self, day: date) -> date:
        """The last business day on or before ``day``."""
        while not self.is_business_day(day):
            day -= ONE_DAY
        return day

    def add_business_days(self, start: date, n: int) -> date:
        """The day n business days after start (before it when n < 0). Rules B1-B5."""
        if isinstance(n, bool) or not isinstance(n, int):
            raise TypeError("n must be an int")
        if n == 0:
            return self.next_business_day(start)
        step = ONE_DAY if n > 0 else -ONE_DAY
        left = abs(n)
        day = self.previous_business_day(start) if n < 0 else start
        while left:
            day += step
            if self.is_business_day(day):
                left -= 1
        return day

    def business_days_between(self, start: date, end: date) -> int:
        """Business days d with start <= d < end; negative when end < start. Rules B6-B7."""
        if end < start:
            return -self.business_days_between(end, start)
        count = 0
        day = start
        while day < end:
            if self.is_business_day(day):
                count += 1
            day += ONE_DAY
        return count

    def ship_date(self, placed_at: datetime, cutoff: time = time(14, 0)) -> date:
        """The day an order placed at placed_at (naive, local time) ships. Rules B8-B11."""
        if placed_at.tzinfo is not None:
            raise ValueError("placed_at must be a naive local datetime")
        day = placed_at.date()
        if self.is_business_day(day) and placed_at.time() < cutoff:
            return day
        return self.next_business_day(day + ONE_DAY)

    def business_days_in_month(self, year: int, month: int) -> list[date]:
        day = date(year, month, 1)
        out = []
        while day.month == month:
            if self.is_business_day(day):
                out.append(day)
            day += ONE_DAY
        return out


def dutch_holidays(year: int) -> list[date]:
    """Fixed-date warehouse holidays in NL. Easter-based days are added by ops each year."""
    return [
        date(year, 1, 1),    # New Year
        date(year, 4, 27),   # King's Day
        date(year, 5, 5),    # Liberation Day
        date(year, 12, 25),  # Christmas
        date(year, 12, 26),  # Boxing Day
    ]
