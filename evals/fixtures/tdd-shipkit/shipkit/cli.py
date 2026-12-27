"""Command line front end.

    python3 -m shipkit.cli quote --size 40x30x20cm --weight "3.1 kg" --to NL --postcode "1012 AB"
    python3 -m shipkit.cli days 2024-03-01 2024-03-31
    python3 -m shipkit.cli country "united states"
"""

from __future__ import annotations

import argparse
import sys
from datetime import date

from .address import normalize_country
from .calendar import BusinessCalendar, dutch_holidays
from .errors import ShipkitError
from .models import Parcel
from .rates import quote
from .units import parse_length, parse_weight


def _size(text: str):
    unit = "cm"
    for suffix in ("cm", "mm", "in", "m"):
        if text.endswith(suffix):
            text, unit = text[: -len(suffix)], suffix
            break
    parts = text.lower().split("x")
    if len(parts) != 3:
        raise argparse.ArgumentTypeError("size must look like 40x30x20cm")
    return tuple(parse_length(f"{p} {unit}") for p in parts)


def _cmd_quote(args) -> int:
    length, width, height = args.size
    parcel = Parcel(length, width, height, parse_weight(args.weight))
    q = quote(parcel, normalize_country(args.to), args.postcode, args.service)
    print(f"billable: {q.billable_kg} kg")
    print(f"base:     {q.base}")
    print(f"fuel:     {q.fuel}")
    if q.remote:
        print(f"remote:   {q.remote}")
    if q.large:
        print(f"large:    {q.large}")
    print(f"total:    {q.total}")
    return 0


def _cmd_days(args) -> int:
    start, end = date.fromisoformat(args.start), date.fromisoformat(args.end)
    years = range(start.year, end.year + 1)
    cal = BusinessCalendar([d for y in years for d in dutch_holidays(y)])
    day, count = start, 0
    while day <= end:
        if cal.is_business_day(day):
            count += 1
        day = date.fromordinal(day.toordinal() + 1)
    print(count)
    return 0


def _cmd_country(args) -> int:
    print(normalize_country(args.text))
    return 0


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="shipkit")
    sub = ap.add_subparsers(dest="cmd", required=True)
    q = sub.add_parser("quote", help="price of one parcel")
    q.add_argument("--size", type=_size, required=True)
    q.add_argument("--weight", required=True)
    q.add_argument("--to", required=True)
    q.add_argument("--postcode", default="")
    q.add_argument("--service", default="standard", choices=["standard", "express"])
    q.set_defaults(func=_cmd_quote)
    d = sub.add_parser("days", help="business days from START to END, both included")
    d.add_argument("start")
    d.add_argument("end")
    d.set_defaults(func=_cmd_days)
    c = sub.add_parser("country", help="normalize a country name")
    c.add_argument("text")
    c.set_defaults(func=_cmd_country)
    args = ap.parse_args(argv)
    try:
        return args.func(args)
    except ShipkitError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
