"""Time helpers. Stored timestamps are aware UTC datetimes; business dates use settings.business_tz()."""

from __future__ import annotations

from datetime import date, datetime, timedelta, timezone

from . import settings


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


def ensure_aware(ts: datetime) -> datetime:
    if ts.tzinfo is None or ts.utcoffset() is None:
        raise ValueError("naive datetime: store timestamps as aware UTC datetimes")
    return ts


def to_business(ts: datetime) -> datetime:
    return ensure_aware(ts).astimezone(settings.business_tz())


def local_date(ts: datetime) -> date:
    """The calendar date of `ts` in the business time zone."""
    return to_business(ts).date()


def month_key(ts: datetime) -> str:
    d = local_date(ts)
    return f"{d.year:04d}-{d.month:02d}"


def business_today() -> date:
    """Today's date in the business time zone."""
    return local_date(utcnow())


def month_start(d: date) -> date:
    return d.replace(day=1)


def next_month_start(d: date) -> date:
    return date(d.year + 1, 1, 1) if d.month == 12 else date(d.year, d.month + 1, 1)


def add_days(d: date, days: int) -> date:
    return d + timedelta(days=days)


def parse_iso(text: str) -> datetime:
    """Parse an ISO-8601 timestamp; a missing offset means UTC."""
    ts = datetime.fromisoformat(text.strip().replace("Z", "+00:00"))
    if ts.tzinfo is None:
        ts = ts.replace(tzinfo=timezone.utc)
    return ts.astimezone(timezone.utc)
