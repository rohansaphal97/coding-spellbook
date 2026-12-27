"""Price catalog with customer tiers.

Prices come from a CSV export of the pricing sheet: sku,tier,price. A SKU must have
a retail price; other tiers fall back to retail times the tier multiplier.
Lookups are cached because the batch job prices thousands of lines per run.
"""

from __future__ import annotations

import csv
import io

from . import settings
from .cache import LookupCache
from .money import Money


class UnknownSku(KeyError):
    pass


class Catalog:
    def __init__(self, currency: str = settings.DEFAULT_CURRENCY):
        self.currency = currency
        self._prices: dict[tuple[str, str], Money] = {}
        # Key on (sku, tier): tiers without an explicit price are derived, but still differ.
        self._lookup = LookupCache(self._resolve, key_len=2)

    @classmethod
    def from_csv(cls, text: str, currency: str = settings.DEFAULT_CURRENCY) -> "Catalog":
        cat = cls(currency)
        for row in csv.DictReader(io.StringIO(text)):
            cat.set_price(row["sku"].strip(), row["tier"].strip(), Money.parse(row["price"], currency))
        return cat

    def set_price(self, sku: str, tier: str, price: Money) -> None:
        if tier not in settings.TIER_MULTIPLIERS:
            raise ValueError(f"unknown tier {tier!r}")
        self._prices[(sku, tier)] = price

    def update_price(self, sku: str, tier: str, price: Money) -> None:
        """Change a price while the process runs (admin tool). Drops cached lookups for the SKU."""
        self.set_price(sku, tier, price)
        self._lookup.invalidate(sku)

    def skus(self) -> list[str]:
        return sorted({sku for sku, _ in self._prices})

    def price_for(self, sku: str, tier: str = "retail") -> Money:
        return self._lookup(sku, tier)

    def _resolve(self, sku: str, tier: str) -> Money:
        if tier not in settings.TIER_MULTIPLIERS:
            raise ValueError(f"unknown tier {tier!r}")
        explicit = self._prices.get((sku, tier))
        if explicit is not None:
            return explicit
        retail = self._prices.get((sku, "retail"))
        if retail is None:
            raise UnknownSku(sku)
        return retail.scale(settings.TIER_MULTIPLIERS[tier])
