"""Packing helpers: which box an item goes in. The rules are in docs/packing.rst."""

from __future__ import annotations

from decimal import Decimal
from typing import Iterable

from .models import Box, Item

DEFAULT_PADDING_CM = Decimal("1")


def fits_as_given(item: Item, box: Box) -> bool:
    """True when the item fits in the box in the orientation given, with no padding.

    Used by the shelf planner, where items are stored upright. Shipping boxes may turn an
    item, see docs/packing.rst.
    """
    return (item.length_cm <= box.length_cm and item.width_cm <= box.width_cm
            and item.height_cm <= box.height_cm)


def total_weight(items: Iterable[Item]) -> Decimal:
    return sum((item.weight_kg for item in items), Decimal("0"))


def gross_weight(item: Item, box: Box) -> Decimal:
    """Weight of the packed box: the item plus the empty box."""
    return item.weight_kg + box.tare_kg


def cheapest_box(boxes: Iterable[Box]) -> Box | None:
    """The cheapest active box, ignoring size. Used for the price list page."""
    best = None
    for box in boxes:
        if box.active and (best is None or box.cost < best.cost):
            best = box
    return best


STANDARD_BOXES = [
    Box("S", Decimal("25"), Decimal("18"), Decimal("10"), Decimal("0.15"), Decimal("5"), Decimal("0.40")),
    Box("M", Decimal("35"), Decimal("25"), Decimal("15"), Decimal("0.30"), Decimal("10"), Decimal("0.65")),
    Box("L", Decimal("50"), Decimal("35"), Decimal("25"), Decimal("0.55"), Decimal("20"), Decimal("1.10")),
    Box("TUBE", Decimal("100"), Decimal("12"), Decimal("12"), Decimal("0.35"), Decimal("8"), Decimal("1.30")),
]
