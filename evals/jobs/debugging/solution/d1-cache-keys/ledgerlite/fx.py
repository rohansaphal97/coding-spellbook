"""Exchange rates by day, for reports in the reporting currency.

A rate is the number of reporting-currency units for one unit of the foreign currency. Rates are
published on business days only. An amount is converted with the rate of its business date; on a
day without a published rate (weekend, holiday) the latest earlier rate is used. See docs/dates.rst.
"""

from __future__ import annotations

import bisect
import csv
import io
from datetime import date
from decimal import Decimal

from . import settings
from .cache import LookupCache
from .money import Money


class NoRate(LookupError):
    pass


class RateTable:
    def __init__(self, reporting: str = settings.DEFAULT_CURRENCY):
        self.reporting = reporting
        self._days: dict[str, list[date]] = {}
        self._rates: dict[str, list[Decimal]] = {}
        # Reports convert thousands of invoices that share a few dozen (currency, day) pairs.
        self._lookup = LookupCache(self._find, key_len=2)

    @classmethod
    def from_csv(cls, text: str, reporting: str = settings.DEFAULT_CURRENCY) -> "RateTable":
        """Rows: day,currency,rate (day as YYYY-MM-DD)."""
        table = cls(reporting)
        for row in csv.DictReader(io.StringIO(text)):
            table.add(row["currency"].strip().upper(), date.fromisoformat(row["day"].strip()), row["rate"].strip())
        return table

    def add(self, currency: str, day: date, rate) -> None:
        """Publish (or correct) the rate of `currency` for `day`."""
        value = Decimal(str(rate))
        if value <= 0:
            raise ValueError("rate must be positive")
        days = self._days.setdefault(currency, [])
        rates = self._rates.setdefault(currency, [])
        idx = bisect.bisect_left(days, day)
        if idx < len(days) and days[idx] == day:
            rates[idx] = value
        else:
            days.insert(idx, day)
            rates.insert(idx, value)
        self._lookup.invalidate(currency)

    def currencies(self) -> list[str]:
        return sorted(self._days)

    def rate_on(self, currency: str, day: date) -> Decimal:
        if currency == self.reporting:
            return Decimal(1)
        return self._lookup(currency, day)

    def _find(self, currency: str, day: date) -> Decimal:
        days = self._days.get(currency)
        if not days:
            raise NoRate(f"no rates for {currency}")
        idx = bisect.bisect_right(days, day) - 1
        if idx < 0:
            raise NoRate(f"no {currency} rate on or before {day}")
        return self._rates[currency][idx]

    def convert(self, amount: Money, day: date) -> Money:
        """`amount` in the reporting currency, with the rate for `day` (rounded half up once)."""
        rate = self.rate_on(amount.currency, day)
        return Money(amount.scale(rate).cents, self.reporting)
