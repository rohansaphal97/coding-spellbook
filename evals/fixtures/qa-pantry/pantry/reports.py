"""Text reports for the volunteers."""

from __future__ import annotations

from datetime import date, timedelta

from .models import Item


def expiring_soon(items: list[Item], today: date, days: int = 3) -> list[Item]:
    """Lots that expire within `days` days (inclusive), soonest first."""
    limit = today + timedelta(days=days)
    return sorted((it for it in items if it.expires <= limit), key=lambda it: it.expires)


def reorder_list(items: list[Item], minimum: dict[str, int]) -> dict[str, int]:
    """SKUs whose stock (all locations) is below the minimum, with the amount to order."""
    totals: dict[str, int] = {}
    for it in items:
        totals[it.sku] = totals.get(it.sku, 0) + it.qty
    return {sku: need - totals.get(sku, 0) for sku, need in minimum.items() if totals.get(sku, 0) < need}


def format_item(it: Item) -> str:
    return f"{it.name} ({it.sku}) at {it.location}: {it.qty} {it.unit}, expires {it.expires.isoformat()}"
