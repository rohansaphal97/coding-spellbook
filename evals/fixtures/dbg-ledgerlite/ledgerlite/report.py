"""Revenue reports over many invoices."""

from __future__ import annotations

from collections import OrderedDict
from datetime import datetime
from typing import Iterable, Iterator

from . import settings, timeutil
from .money import Money


def iter_pages(items: list, page_size: int) -> Iterator[list]:
    """Yield consecutive pages of `items` (the report UI shows one page at a time)."""
    if page_size <= 0:
        raise ValueError("page_size must be positive")
    for start in range(0, len(items), page_size):
        yield items[start:start + page_size]


def page_count(n_items: int, page_size: int) -> int:
    return (n_items + page_size - 1) // page_size


def monthly_totals(invoices: Iterable, currency: str = settings.DEFAULT_CURRENCY) -> "OrderedDict[str, Money]":
    """Total invoiced (after discounts, with tax) per business month "YYYY-MM", oldest first."""
    sums: dict[str, Money] = {}
    for inv in invoices:
        key = timeutil.month_key(inv.issued_at)
        sums[key] = sums.get(key, Money.zero(currency)) + inv.total()
    return OrderedDict(sorted(sums.items()))


def tax_by_month(invoices: Iterable, currency: str = settings.DEFAULT_CURRENCY) -> "OrderedDict[str, Money]":
    sums: dict[str, Money] = {}
    for inv in invoices:
        key = timeutil.month_key(inv.issued_at)
        sums[key] = sums.get(key, Money.zero(currency)) + inv.tax()
    return OrderedDict(sorted(sums.items()))


def revenue_by_customer(invoices: Iterable, currency: str = settings.DEFAULT_CURRENCY) -> dict[str, Money]:
    sums: dict[str, Money] = {}
    for inv in invoices:
        sums[inv.customer.id] = sums.get(inv.customer.id, Money.zero(currency)) + inv.total()
    return sums


def overdue(invoices: Iterable, today) -> list:
    """Invoices whose due date is before `today` (a business date)."""
    return [inv for inv in invoices if inv.due_date() < today]


def monthly_totals_converted(invoices: Iterable, rates) -> "OrderedDict[str, Money]":
    """Like monthly_totals, but every invoice is converted to the reporting currency of `rates`
    (an fx.RateTable) at the rate of its issue date."""
    sums: dict[str, Money] = {}
    for inv in invoices:
        key = timeutil.month_key(inv.issued_at)
        sums[key] = sums.get(key, Money.zero(rates.reporting)) + inv.converted_total(rates)
    return OrderedDict(sorted(sums.items()))


AGING_BUCKETS = [(0, "current"), (1, "1-30"), (31, "31-60"), (61, "61-90"), (91, "90+")]


def aging_bucket(days_overdue: int) -> str:
    name = AGING_BUCKETS[0][1]
    for limit, label in AGING_BUCKETS:
        if days_overdue >= limit:
            name = label
    return name


def aging(accounts: Iterable, as_of: datetime) -> "OrderedDict[str, Money]":
    """Receivables aging as of the instant `as_of`: the open amount of every invoice, by how many
    days past its due date it is on the business date of `as_of`."""
    today = timeutil.local_date(as_of)
    sums: "OrderedDict[str, Money]" = OrderedDict((label, None) for _, label in AGING_BUCKETS)
    for account in accounts:
        due = account.balances()
        for inv in account.open_invoices():
            label = aging_bucket((today - inv.due_date()).days)
            current = sums[label] or Money.zero(account.currency)
            sums[label] = current + due[inv.number]
    return OrderedDict((label, amount) for label, amount in sums.items() if amount is not None)
