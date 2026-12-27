"""Weight and length parsing. Weights are kg and lengths are cm everywhere else in shipkit."""

from __future__ import annotations

import re
from decimal import Decimal, InvalidOperation

_KG_PER = {
    "kg": Decimal("1"),
    "g": Decimal("0.001"),
    "lb": Decimal("0.45359237"),
    "oz": Decimal("0.028349523125"),
}

_CM_PER = {
    "cm": Decimal("1"),
    "mm": Decimal("0.1"),
    "m": Decimal("100"),
    "in": Decimal("2.54"),
}

_QUANTITY = re.compile(r"^\s*(-?\d+(?:\.\d+)?)\s*([a-zA-Z]+)\s*$")


def require_decimal(value: object, what: str) -> Decimal:
    """Return value as a Decimal. Floats are refused; ints are accepted."""
    if isinstance(value, bool):
        raise TypeError(f"{what} must be a Decimal, not bool")
    if isinstance(value, float):
        raise TypeError(f"{what} must be a Decimal, not float")
    if isinstance(value, int):
        return Decimal(value)
    if not isinstance(value, Decimal):
        raise TypeError(f"{what} must be a Decimal, not {type(value).__name__}")
    if not value.is_finite():
        raise ValueError(f"{what} must be finite")
    return value


def _parse(text: str, table: dict[str, Decimal], what: str) -> Decimal:
    if not isinstance(text, str):
        raise TypeError(f"{what} must be text")
    m = _QUANTITY.match(text)
    if not m:
        raise ValueError(f"cannot read {what}: {text!r}")
    number, unit = m.groups()
    factor = table.get(unit.lower())
    if factor is None:
        raise ValueError(f"unknown {what} unit {unit!r}; use one of {', '.join(table)}")
    try:
        value = Decimal(number)
    except InvalidOperation as exc:  # pragma: no cover - the regex already checked
        raise ValueError(f"cannot read {what}: {text!r}") from exc
    if value < 0:
        raise ValueError(f"{what} cannot be negative: {text!r}")
    return value * factor


def parse_weight(text: str) -> Decimal:
    """'1.2 kg', '500 g', '2 lb' or '8 oz' -> kg as a Decimal (not rounded)."""
    return _parse(text, _KG_PER, "weight")


def parse_length(text: str) -> Decimal:
    """'30 cm', '300 mm', '1.2 m' or '12 in' -> cm as a Decimal (not rounded)."""
    return _parse(text, _CM_PER, "length")


def format_kg(kg: Decimal) -> str:
    """Weight for people: '1.5 kg', '0.25 kg', '12 kg'."""
    kg = require_decimal(kg, "weight")
    text = f"{kg.normalize():f}"
    return f"{text} kg"


def format_cm(cm: Decimal) -> str:
    cm = require_decimal(cm, "length")
    return f"{cm.normalize():f} cm"
