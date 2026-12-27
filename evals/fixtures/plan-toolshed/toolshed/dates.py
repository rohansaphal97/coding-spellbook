"""Date helpers. All dates in toolshed are calendar dates (no time of day)."""

from datetime import date, datetime

DATE_FMT = "%d/%m/%Y"


def parse_date(text):
    return datetime.strptime(text.strip(), DATE_FMT).date()


def format_date(value):
    return value.strftime(DATE_FMT)


def days_between(start, end):
    """Whole days from start to end (negative when end is before start)."""
    return (end - start).days


def today():
    return date.today()
