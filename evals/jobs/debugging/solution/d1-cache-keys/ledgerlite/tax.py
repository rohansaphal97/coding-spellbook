"""Sales tax by region. Rates are decimal strings so that no float enters the math.

Region names come from the CRM and are not consistent ("North", "north ", "NORTH"); they are
matched without regard to case or surrounding spaces. The finance admin tool changes rates
with set_rate() while the invoice batch runs; a new rate applies to the next invoice.
"""

from __future__ import annotations

from decimal import Decimal

from .cache import LookupCache
from .money import Money

RATES = {
    "north": "0.0825",
    "south": "0.0600",
    "east": "0.0725",
    "west": "0.0000",
}


class UnknownRegion(KeyError):
    pass


def region_key(region: str) -> str:
    return region.strip().lower()


def _load_rate(key: str) -> Decimal:
    try:
        return Decimal(RATES[key])
    except KeyError as exc:
        raise UnknownRegion(key) from exc


_rates = LookupCache(_load_rate, key_len=1, max_size=256)


def rate_for(region: str) -> Decimal:
    return _rates(region_key(region))


def set_rate(region: str, rate: str) -> None:
    """Change the rate of a region (admin tool). Takes effect for the next invoice."""
    key = region_key(region)
    if key not in RATES:
        raise UnknownRegion(region)
    value = Decimal(rate)
    if not Decimal(0) <= value < Decimal(1):
        raise ValueError("rate must be a fraction between 0 and 1")
    RATES[key] = str(value)
    _rates.invalidate(key)


def compute_tax(net: Money, region: str) -> Money:
    """Tax for a taxable net amount, rounded once on the invoice total (not per line)."""
    rate = rate_for(region)
    if net.cents <= 0:
        return Money.zero(net.currency)
    return net.scale(rate)
