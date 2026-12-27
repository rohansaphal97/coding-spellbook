"""Invoices: lines priced from the catalog, discounts, tax and due date."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date, datetime
from typing import Optional

from . import settings, timeutil
from .catalog import Catalog
from .discounts import apply_discounts
from .money import Money, total
from .periods import Period, prorate
from .tax import compute_tax


@dataclass(frozen=True)
class Customer:
    id: str
    name: str
    tier: str = "retail"
    region: str = "north"
    # Payment terms in days. None means the default (settings.PAYMENT_TERMS_DAYS);
    # 0 means "due on receipt" (due on the issue date).
    terms_days: Optional[int] = None


@dataclass(frozen=True)
class Line:
    sku: str
    description: str
    qty: int
    unit_price: Money

    @property
    def total(self) -> Money:
        return self.unit_price.times(self.qty)


@dataclass
class Invoice:
    number: str
    customer: Customer
    issued_at: datetime
    currency: str = settings.DEFAULT_CURRENCY
    lines: list[Line] = field(default_factory=list)
    rules: list = field(default_factory=list)

    def __post_init__(self) -> None:
        timeutil.ensure_aware(self.issued_at)

    # -- building --------------------------------------------------------------------------------

    def add_item(self, catalog: Catalog, sku: str, qty: int = 1, description: str = "") -> Line:
        if qty <= 0:
            raise ValueError("qty must be positive")
        price = catalog.price_for(sku, self.customer.tier)
        line = Line(sku, description or sku, qty, price)
        self.lines.append(line)
        return line

    def add_plan_change(self, sku: str, old_price: Money, new_price: Money, change_day: date,
                        period: Period) -> Line:
        """Charge the price difference for the rest of the period after a mid-period upgrade."""
        diff = prorate(new_price, change_day, period) - prorate(old_price, change_day, period)
        line = Line(sku, f"plan change {change_day.isoformat()}", 1, diff)
        self.lines.append(line)
        return line

    def add_rule(self, rule) -> None:
        self.rules.append(rule)

    # -- amounts ---------------------------------------------------------------------------------

    def subtotal(self) -> Money:
        return total((line.total for line in self.lines), self.currency)

    def discounts(self) -> list[Money]:
        return apply_discounts(self.lines, self.rules)

    def discount_total(self) -> Money:
        return total(self.discounts(), self.currency)

    def net(self) -> Money:
        return self.subtotal() - self.discount_total()

    def tax(self) -> Money:
        return compute_tax(self.net(), self.customer.region)

    def total(self) -> Money:
        return self.net() + self.tax()

    # -- dates -----------------------------------------------------------------------------------

    def issue_date(self) -> date:
        return timeutil.local_date(self.issued_at)

    def terms_days(self) -> int:
        terms = self.customer.terms_days
        return settings.PAYMENT_TERMS_DAYS if terms is None else terms

    def due_date(self) -> date:
        return timeutil.add_days(self.issue_date(), self.terms_days())

    def converted_total(self, rates) -> Money:
        """The total in the reporting currency of `rates` (an fx.RateTable), at the issue date's rate."""
        return rates.convert(self.total(), self.issue_date())

    def installments(self, count: int) -> list[Money]:
        return self.total().allocate(count)
