"""Plain-text shipping labels for the thermal printer (fixed-width, 38 columns)."""

from __future__ import annotations

from datetime import date

from .address import label_lines
from .models import Address
from .units import format_kg

WIDTH = 38
SENDER = ["Shipkit Demo Shop", "Warehouse 1", "1000 AA AMSTERDAM", "NETHERLANDS"]


def _box(lines: list[str]) -> list[str]:
    top = "+" + "-" * (WIDTH - 2) + "+"
    body = [f"| {line[:WIDTH - 4]:<{WIDTH - 4}} |" for line in lines]
    return [top, *body, top]


def render_label(order_id: str, address: Address, weight_kg, service: str, ship_on: date) -> str:
    """The label text. The service code is printed large on the first line."""
    head = f"{service.upper():<10}{order_id:>{WIDTH - 14}}"
    lines = [head, ""]
    lines += ["FROM:"] + [f"  {s}" for s in SENDER]
    lines += ["", "TO:"] + [f"  {s}" for s in label_lines(address)]
    lines += ["", f"Weight: {format_kg(weight_kg)}", f"Ship on: {ship_on.isoformat()}"]
    return "\n".join(_box(lines)) + "\n"
