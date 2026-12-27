"""Billing periods anchored on a day of the month, and proration for mid-period plan changes."""

from __future__ import annotations

import calendar
from dataclasses import dataclass
from datetime import date
from decimal import Decimal

from .money import Money


@dataclass(frozen=True)
class Period:
    start: date  # first day, inclusive
    end: date  # first day of the next period, exclusive

    @property
    def days(self) -> int:
        return (self.end - self.start).days

    def contains(self, d: date) -> bool:
        return self.start <= d < self.end


def _anchor(year: int, month: int, anchor_day: int) -> date:
    last = calendar.monthrange(year, month)[1]
    return date(year, month, min(anchor_day, last))


def _next_month(year: int, month: int) -> tuple[int, int]:
    return (year + 1, 1) if month == 12 else (year, month + 1)


def _prev_month(year: int, month: int) -> tuple[int, int]:
    return (year - 1, 12) if month == 1 else (year, month - 1)


def period_containing(d: date, anchor_day: int) -> Period:
    """The billing period that contains `d` for a subscription billed on `anchor_day` (1-31)."""
    if not 1 <= anchor_day <= 31:
        raise ValueError("anchor_day must be 1..31")
    this_anchor = _anchor(d.year, d.month, anchor_day)
    if d >= this_anchor:
        ny, nm = _next_month(d.year, d.month)
        return Period(this_anchor, _anchor(ny, nm, anchor_day))
    py, pm = _prev_month(d.year, d.month)
    return Period(_anchor(py, pm, anchor_day), this_anchor)


def prorate(amount: Money, change_day: date, period: Period) -> Money:
    """The part of `amount` for the days from `change_day` (inclusive) to the period end."""
    if not period.contains(change_day):
        raise ValueError(f"{change_day} is not in period {period.start}..{period.end}")
    remaining = (period.end - change_day).days
    return amount.scale(Decimal(remaining) / Decimal(period.days))
