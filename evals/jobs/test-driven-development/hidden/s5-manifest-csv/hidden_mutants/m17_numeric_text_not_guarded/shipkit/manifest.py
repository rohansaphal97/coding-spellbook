"""The nightly manifest: one CSV row per parcel, uploaded to the carrier.

The format is in docs/manifest.rst.
"""

from __future__ import annotations

from decimal import ROUND_HALF_UP, Decimal

from .errors import ManifestError

COLUMNS = [
    "order_id",
    "name",
    "line1",
    "city",
    "postcode",
    "country",
    "weight_kg",
    "service",
    "price",
]

PLACES = {"weight_kg": Decimal("0.001"), "price": Decimal("0.01")}  # M5
FORMULA_START = ("=", "+", "-", "@", "\t", "\r")                     # M8
NEEDS_QUOTES = (",", '"', "\r", "\n")                                 # M7
EOL = "\r\n"                                                          # M4


def _text(column: str, value: object) -> str:
    if value is None:
        return ""
    if isinstance(value, float):
        raise TypeError(f"{column}: floats are not allowed, use Decimal")
    if column in PLACES and isinstance(value, Decimal):
        return str(value.quantize(PLACES[column], rounding=ROUND_HALF_UP))
    text = str(value)
    if not isinstance(value, Decimal) and text.startswith(FORMULA_START) and not text.lstrip("+-").replace(".", "", 1).isdigit():
        text = "'" + text
    return text


def _quote(text: str) -> str:
    if any(ch in text for ch in NEEDS_QUOTES) or text[:1] == " " or text[-1:] == " ":
        return '"' + text.replace('"', '""') + '"'
    return text


def to_csv(rows: list[dict]) -> str:
    """The manifest text for a list of rows (one dict per parcel)."""
    lines = [",".join(COLUMNS)]
    for row in rows:
        unknown = [key for key in row if key not in COLUMNS]
        if unknown:
            raise ManifestError(f"unknown manifest column {unknown[0]!r}")
        lines.append(",".join(_quote(_text(col, row.get(col))) for col in COLUMNS))
    return "".join(line + EOL for line in lines)


def manifest_name(day, depot: str = "AMS1") -> str:
    """File name for the upload: 'AMS1-2024-03-08.csv'."""
    return f"{depot}-{day.isoformat()}.csv"
