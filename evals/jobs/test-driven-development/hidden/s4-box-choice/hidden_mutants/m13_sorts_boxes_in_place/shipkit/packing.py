"""Packing helpers: which box an item goes in. The rules are in docs/packing.rst."""

from __future__ import annotations

from decimal import Decimal
from typing import Iterable

from .models import Box, Item
from .units import require_decimal

DEFAULT_PADDING_CM = Decimal("1")


def fits_as_given(item: Item, box: Box) -> bool:
    """True when the item fits in the box in the orientation given, with no padding.

    Used by the shelf planner, where items are stored upright. Shipping boxes may turn an
    item, see docs/packing.rst.
    """
    return (item.length_cm <= box.length_cm and item.width_cm <= box.width_cm
            and item.height_cm <= box.height_cm)


def fits_turned(item: Item, box: Box, padding_cm: Decimal = DEFAULT_PADDING_CM) -> bool:
    """True when the item fits the box in some orientation, with padding on both ends (P1)."""
    item_sides = sorted(item.sides, reverse=True)
    box_sides = sorted(box.sides, reverse=True)
    return all(i + 2 * padding_cm <= b for i, b in zip(item_sides, box_sides))


def choose_box(item: Item, boxes: list[Box], padding_cm: Decimal = DEFAULT_PADDING_CM) -> Box | None:
    """The box to ship one item in, or None. Rules P1-P7 in docs/packing.rst."""
    padding_cm = require_decimal(padding_cm, "padding_cm")
    if padding_cm < 0:
        raise ValueError("padding_cm cannot be negative")
    boxes.sort(key=lambda b: (b.cost, b.volume_cm3))
    best = None
    best_key = None
    for index, box in enumerate(boxes):
        if not box.active:
            continue
        if not fits_turned(item, box, padding_cm):
            continue
        if gross_weight(item, box) > box.max_gross_kg:
            continue
        key = (box.cost, box.volume_cm3, index)
        if best_key is None or key < best_key:
            best, best_key = box, key
    return best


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
