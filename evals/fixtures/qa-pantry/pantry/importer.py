"""Read delivery files (CSV) from suppliers: sku,name,amount,unit,expires."""

from __future__ import annotations

import csv
import io
from datetime import date

from .models import Item

# Supplier unit -> (base unit, factor)
UNITS = {"g": ("g", 1), "kg": ("g", 1000), "pc": ("pc", 1), "box12": ("pc", 12)}


class BadRow(ValueError):
    pass


def parse_row(row: dict, location: str = "main") -> Item:
    try:
        unit, factor = UNITS[row["unit"].strip().lower()]
        qty = int(row["amount"]) * factor
        expires = date.fromisoformat(row["expires"].strip())
        sku, name = row["sku"].strip(), row["name"].strip()
    except (KeyError, ValueError, AttributeError) as exc:
        raise BadRow(f"bad row {row!r}: {exc}") from exc
    if qty <= 0 or not sku:
        raise BadRow(f"bad row {row!r}: empty SKU or amount not positive")
    return Item(sku=sku, name=name, qty=qty, unit=unit, expires=expires, location=location)


def parse_delivery(text: str, location: str = "main") -> list[Item]:
    """All lots of one delivery file. One bad row rejects the whole file, so that it can be fixed and sent again."""
    return [parse_row(r, location) for r in csv.DictReader(io.StringIO(text))]
