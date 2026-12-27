"""Customer accounts: invoices, payments and credit notes, and how money is applied to invoices.

The rules are in docs/payments.rst. In short:

- Payments and credit notes are applied in the order they were received (then by reference).
- A credit note that names an invoice reduces that invoice first, up to its balance.
- Any other amount goes to the open invoices oldest first: by issue time, then by invoice number in
  numeric order (INV-998 before INV-1010).
- What is left stays on the account as unapplied credit; it is not lost.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import datetime
from typing import Optional, Union

from . import settings, timeutil
from .money import Money, total

_NUMBER = re.compile(r"^(\D*)(\d+)$")


def number_key(number: str) -> tuple:
    """Sort key for document numbers: "INV-998" < "INV-1010". Numbers without digits sort first."""
    m = _NUMBER.match(number.strip())
    if m is None:
        return (number, -1)
    return (m.group(1), int(m.group(2)))


@dataclass(frozen=True)
class Payment:
    ref: str
    customer_id: str
    amount: Money
    received_at: datetime

    def __post_init__(self) -> None:
        timeutil.ensure_aware(self.received_at)
        if self.amount.cents <= 0:
            raise ValueError("a payment must be positive")

    @property
    def when(self) -> datetime:
        return self.received_at


@dataclass(frozen=True)
class CreditNote:
    ref: str
    customer_id: str
    amount: Money
    issued_at: datetime
    invoice_number: Optional[str] = None  # the invoice it corrects, if any

    def __post_init__(self) -> None:
        timeutil.ensure_aware(self.issued_at)
        if self.amount.cents <= 0:
            raise ValueError("a credit note must be positive")

    @property
    def when(self) -> datetime:
        return self.issued_at


@dataclass(frozen=True)
class Application:
    source: str  # payment or credit note ref
    invoice_number: Optional[str]  # None: left on the account as unapplied credit
    amount: Money


class UnknownInvoice(KeyError):
    pass


def _smaller(a: Money, b: Money) -> Money:
    return a if a <= b else b


class Account:
    """Everything the business has billed to and received from one customer."""

    def __init__(self, customer, currency: str = settings.DEFAULT_CURRENCY):
        self.customer = customer
        self.currency = currency
        self.invoices: list = []
        self.payments: list[Payment] = []
        self.credits: list[CreditNote] = []

    # -- adding documents --------------------------------------------------------------------------

    def add_invoice(self, invoice) -> None:
        if invoice.customer.id != self.customer.id:
            raise ValueError(f"invoice {invoice.number} is for {invoice.customer.id}")
        if invoice.currency != self.currency:
            raise ValueError(f"invoice {invoice.number} is in {invoice.currency}")
        if any(inv.number == invoice.number for inv in self.invoices):
            raise ValueError(f"duplicate invoice {invoice.number}")
        self.invoices.append(invoice)

    def add_payment(self, payment: Payment) -> None:
        self._check_doc(payment)
        self.payments.append(payment)

    def add_credit(self, note: CreditNote) -> None:
        self._check_doc(note)
        if note.invoice_number is not None and self.invoice(note.invoice_number) is None:
            raise UnknownInvoice(note.invoice_number)
        self.credits.append(note)

    def _check_doc(self, doc: Union[Payment, CreditNote]) -> None:
        if doc.customer_id != self.customer.id:
            raise ValueError(f"{doc.ref} is for {doc.customer_id}")
        if doc.amount.currency != self.currency:
            raise ValueError(f"{doc.ref} is in {doc.amount.currency}")

    def invoice(self, number: str):
        for inv in self.invoices:
            if inv.number == number:
                return inv
        return None

    # -- applying money ----------------------------------------------------------------------------

    def open_order(self) -> list:
        """Invoices in the order that money is applied to them: oldest first."""
        return sorted(self.invoices, key=lambda inv: (inv.issued_at, number_key(inv.number)))

    def _receipts(self) -> list[Union[Payment, CreditNote]]:
        return sorted([*self.credits, *self.payments], key=lambda doc: (doc.when, number_key(doc.ref)))

    def applications(self) -> list[Application]:
        """Replay every payment and credit note and return where each amount went."""
        balances = {inv.number: inv.total() for inv in self.invoices}
        order = self.open_order()
        out: list[Application] = []
        for doc in self._receipts():
            left = doc.amount
            target = doc.invoice_number if isinstance(doc, CreditNote) else None
            if target is not None:
                used = _smaller(left, balances[target])
                if used.cents > 0:
                    balances[target] = balances[target] - used
                    out.append(Application(doc.ref, target, used))
                    left = left - used
            for inv in order:
                if left.is_zero():
                    break
                due = balances[inv.number]
                if due.cents <= 0:
                    continue
                used = _smaller(left, due)
                balances[inv.number] = due - used
                out.append(Application(doc.ref, inv.number, used))
                left = left - used
            if not left.is_zero():
                out.append(Application(doc.ref, None, left))
        return out

    def balances(self) -> dict[str, Money]:
        """Amount still due on each invoice, after every payment and credit note."""
        due = {inv.number: inv.total() for inv in self.invoices}
        for app in self.applications():
            if app.invoice_number is not None:
                due[app.invoice_number] = due[app.invoice_number] - app.amount
        return due

    def open_invoices(self) -> list:
        due = self.balances()
        return [inv for inv in self.open_order() if due[inv.number].cents > 0]

    def unapplied(self) -> Money:
        """Money received that is not applied to any invoice yet (customer credit)."""
        return total((a.amount for a in self.applications() if a.invoice_number is None), self.currency)

    def balance(self) -> Money:
        """Invoiced minus received. Negative when the customer has credit."""
        billed = total((inv.total() for inv in self.invoices), self.currency)
        received = total((d.amount for d in self._receipts()), self.currency)
        return billed - received
