"""Unit conversion. Every metric is stored in one base unit."""

from __future__ import annotations

METRIC_OF_UNIT = {
    "m": "water_level", "ft": "water_level",
    "kmh": "wind", "mph": "wind", "kn": "wind",
    "c": "temp", "f": "temp",
}
BASE_UNIT = {"water_level": "m", "wind": "kmh", "temp": "c"}

_TO_BASE = {
    "m": lambda v: v,
    "ft": lambda v: v * 0.3048,
    "kmh": lambda v: v,
    "mph": lambda v: v * 1.609344,
    "kn": lambda v: v * 1.852,
    "c": lambda v: v,
    "f": lambda v: (v - 32.0) * 5.0 / 9.0,
}


class UnknownUnit(ValueError):
    pass


def metric_of(unit: str) -> str:
    try:
        return METRIC_OF_UNIT[unit.strip().lower()]
    except KeyError as exc:
        raise UnknownUnit(unit) from exc


def to_base(value: float, unit: str) -> tuple[float, str]:
    """Convert to the metric's base unit. Returns (value, base_unit)."""
    u = unit.strip().lower()
    metric = metric_of(u)
    return round(_TO_BASE[u](value), 4), BASE_UNIT[metric]
