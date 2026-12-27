from datetime import datetime, timedelta, timezone

from tidewatch.parse import make_reading


def utc(*args):
    return datetime(*args, tzinfo=timezone.utc)


def reading(station="Gull Point", ts=None, value=1.0, unit="m"):
    return make_reading(station, ts or utc(2024, 7, 1, 10, 0), value, unit)


def series(station, start, count, step_minutes=10, value=1.0, unit="m"):
    return [reading(station, start + timedelta(minutes=i * step_minutes), value + i * 0.01, unit)
            for i in range(count)]
