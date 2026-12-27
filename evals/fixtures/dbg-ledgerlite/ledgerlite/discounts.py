"""Discount rules applied to invoice lines before tax."""

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal

from .money import Money


@dataclass(frozen=True)
class PercentOff:
    """Percent off every line whose SKU starts with `sku_prefix` ("" = all lines)."""

    percent: int
    sku_prefix: str = ""
    code: str = ""

    def discount_for(self, sku: str, line_total: Money) -> Money:
        if not sku.startswith(self.sku_prefix):
            return Money.zero(line_total.currency)
        return line_total.scale(Decimal(self.percent) / 100)


@dataclass(frozen=True)
class FixedOff:
    """A fixed amount off the first matching line, never more than the line total."""

    amount: Money
    sku_prefix: str = ""
    code: str = ""

    def discount_for(self, sku: str, line_total: Money) -> Money:
        if not sku.startswith(self.sku_prefix):
            return Money.zero(line_total.currency)
        if line_total <= self.amount:
            return line_total
        return self.amount


def apply_discounts(lines, rules) -> list[Money]:
    """Return the discount for each line (same order). FixedOff applies at most once per invoice;
    a line never goes below zero."""
    used_fixed: set[int] = set()
    discounts = []
    for line in lines:
        total_off = Money.zero(line.total.currency)
        for idx, rule in enumerate(rules):
            if isinstance(rule, FixedOff):
                if idx in used_fixed:
                    continue
                off = rule.discount_for(line.sku, line.total - total_off)
                if not off.is_zero():
                    used_fixed.add(idx)
            else:
                off = rule.discount_for(line.sku, line.total)
            total_off = total_off + off
        if line.total < total_off:
            total_off = line.total
        discounts.append(total_off)
    return discounts
