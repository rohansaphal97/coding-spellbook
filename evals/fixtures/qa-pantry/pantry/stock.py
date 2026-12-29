"""Stock changes. Each function takes a list of lots and returns a new list; the caller saves it."""

from __future__ import annotations

from dataclasses import replace

from .models import Item


class InsufficientStock(Exception):
    pass


def total(items: list[Item], sku: str, location: str = "main") -> int:
    return sum(it.qty for it in items if it.sku == sku and it.location == location)


def add_stock(items: list[Item], new: Item) -> list[Item]:
    """Add a delivered lot. A lot of the same SKU, location and expiry date grows; other dates stay separate."""
    out = list(items)
    for i, it in enumerate(out):
        if it.sku == new.sku and it.location == new.location and it.expires == new.expires:
            out[i] = replace(it, qty=it.qty + new.qty)
            return out
    out.append(new)
    return out


def remove_stock(items: list[Item], sku: str, qty: int, location: str = "main") -> list[Item]:
    """Take qty units out, oldest expiry first. Empty lots are dropped."""
    if qty <= 0:
        raise ValueError("qty must be positive")
    have = total(items, sku, location)
    if have < qty:
        raise InsufficientStock(f"{sku}: need {qty}, have {have}")
    lots = sorted((i for i, it in enumerate(items) if it.sku == sku and it.location == location),
                  key=lambda i: items[i].expires)
    out = list(items)
    left = qty
    for i in lots:
        take = min(out[i].qty, left)
        out[i] = replace(out[i], qty=out[i].qty - take)
        left -= take
        if left == 0:
            break
    return [it for it in out if it.qty > 0]
