"""How values look on the wire (docs/api-guidelines.rst rules 4 and 5)."""
from __future__ import annotations

import datetime as dt

CURRENCY = "EUR"


def ts(value: dt.datetime | None) -> str | None:
    """A UTC timestamp with whole seconds: 2026-03-10T09:30:00Z."""
    if value is None:
        return None
    return value.astimezone(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def day(value: dt.date | None) -> str | None:
    return None if value is None else value.isoformat()


def money(amount_minor: int, currency: str = CURRENCY) -> dict:
    return {"amount_minor": int(amount_minor), "currency": currency}


def http_date(value: dt.date | dt.datetime) -> str:
    """An HTTP date (IMF-fixdate): Wed, 09 Sep 2026 00:00:00 GMT."""
    if not isinstance(value, dt.datetime):
        value = dt.datetime(value.year, value.month, value.day, tzinfo=dt.timezone.utc)
    return value.astimezone(dt.timezone.utc).strftime("%a, %d %b %Y %H:%M:%S GMT")
