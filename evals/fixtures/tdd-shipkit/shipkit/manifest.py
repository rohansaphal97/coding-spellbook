"""The nightly manifest: one CSV row per parcel, uploaded to the carrier.

The format is in docs/manifest.rst.
"""

from __future__ import annotations

from decimal import Decimal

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


def _cell(value: object) -> str:
    if isinstance(value, Decimal):
        return str(value)
    return str(value)


def to_csv(rows: list[dict]) -> str:
    """The manifest text for a list of rows (one dict per parcel)."""
    lines = [",".join(COLUMNS)]
    for row in rows:
        lines.append(",".join(_cell(row.get(col, "")) for col in COLUMNS))
    return "\n".join(lines)


def manifest_name(day, depot: str = "AMS1") -> str:
    """File name for the upload: 'AMS1-2024-03-08.csv'."""
    return f"{depot}-{day.isoformat()}.csv"
