"""Data classes shared by the modules."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from decimal import Decimal

from .errors import InvalidParcel
from .units import require_decimal


def _positive(value: object, what: str) -> Decimal:
    value = require_decimal(value, what)
    if value <= 0:
        raise InvalidParcel(f"{what} must be greater than 0, got {value}")
    return value


@dataclass(frozen=True)
class Address:
    name: str
    line1: str
    city: str
    postcode: str
    country: str
    line2: str = ""
    phone: str = ""


@dataclass(frozen=True)
class Parcel:
    """A closed parcel. Lengths in cm, weight in kg."""

    length_cm: Decimal
    width_cm: Decimal
    height_cm: Decimal
    weight_kg: Decimal

    def __post_init__(self) -> None:
        for name in ("length_cm", "width_cm", "height_cm", "weight_kg"):
            object.__setattr__(self, name, _positive(getattr(self, name), name))

    @property
    def sides(self) -> tuple[Decimal, Decimal, Decimal]:
        return (self.length_cm, self.width_cm, self.height_cm)


@dataclass(frozen=True)
class Item:
    """One product as it is stored on the shelf. Lengths in cm, weight in kg."""

    sku: str
    length_cm: Decimal
    width_cm: Decimal
    height_cm: Decimal
    weight_kg: Decimal

    def __post_init__(self) -> None:
        for name in ("length_cm", "width_cm", "height_cm", "weight_kg"):
            object.__setattr__(self, name, _positive(getattr(self, name), name))

    @property
    def sides(self) -> tuple[Decimal, Decimal, Decimal]:
        return (self.length_cm, self.width_cm, self.height_cm)


@dataclass(frozen=True)
class Box:
    """A shipping box. Inner sizes in cm. tare_kg is the empty box; max_gross_kg is box + contents."""

    name: str
    length_cm: Decimal
    width_cm: Decimal
    height_cm: Decimal
    tare_kg: Decimal
    max_gross_kg: Decimal
    cost: Decimal
    active: bool = True

    def __post_init__(self) -> None:
        for name in ("length_cm", "width_cm", "height_cm", "max_gross_kg"):
            object.__setattr__(self, name, _positive(getattr(self, name), name))
        for name in ("tare_kg", "cost"):
            value = require_decimal(getattr(self, name), name)
            if value < 0:
                raise InvalidParcel(f"{name} cannot be negative, got {value}")
            object.__setattr__(self, name, value)

    @property
    def sides(self) -> tuple[Decimal, Decimal, Decimal]:
        return (self.length_cm, self.width_cm, self.height_cm)

    @property
    def volume_cm3(self) -> Decimal:
        return self.length_cm * self.width_cm * self.height_cm


@dataclass
class Order:
    order_id: str
    address: Address
    items: list[Item] = field(default_factory=list)
    placed_at: datetime | None = None
    service: str = "standard"
