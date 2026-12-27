"""Monthly customer statements.

A statement covers one business month: the days from the 1st to the last day of the month in the
business time zone (docs/dates.rst).

- opening balance: everything invoiced before the month, minus everything paid or credited before it;
- lines: the invoices (+), payments (-) and credit notes (-) dated in the month, in time order; on
  the same instant invoices come first, then credit notes, then payments, each by number in
  numeric order;
- closing balance: the opening balance plus the lines.

The closing balance of one month is always the opening balance of the next month.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date, datetime

from . import timeutil
from .money import Money, total
from .payments import number_key

KIND_ORDER = {"invoice": 0, "credit": 1, "payment": 2}


@dataclass(frozen=True)
class StatementLine:
    when: datetime
    kind: str  # "invoice", "credit" or "payment"
    ref: str
    amount: Money  # positive for invoices, negative for payments and credit notes


@dataclass
class Statement:
    customer_id: str
    month: str  # "YYYY-MM"
    opening: Money
    lines: list[StatementLine] = field(default_factory=list)

    @property
    def closing(self) -> Money:
        return self.opening + total((line.amount for line in self.lines), self.opening.currency)

    def format(self) -> str:
        rows = [f"Statement {self.month} for {self.customer_id}", f"{'opening':<32}{self.opening.format():>18}"]
        for line in self.lines:
            label = f"{timeutil.local_date(line.when).isoformat()} {line.kind} {line.ref}"
            rows.append(f"{label:<32}{line.amount.format():>18}")
        rows.append(f"{'closing':<32}{self.closing.format():>18}")
        return "\n".join(rows)


def _day(ts: datetime) -> date:
    """The business date of a document."""
    return timeutil.local_date(ts)


def _line_order(line: StatementLine) -> tuple:
    return (line.when, KIND_ORDER[line.kind], number_key(line.ref))


def build(account, year: int, month: int) -> Statement:
    first = date(year, month, 1)
    after = timeutil.next_month_start(first)
    zero = Money.zero(account.currency)
    opening = zero
    lines: list[StatementLine] = []

    for inv in account.invoices:
        d = _day(inv.issued_at)
        if d < first:
            opening = opening + inv.total()
        elif d < after:
            lines.append(StatementLine(inv.issued_at, "invoice", inv.number, inv.total()))

    for note in account.credits:
        d = _day(note.issued_at)
        if d < first:
            opening = opening - note.amount
        elif d < after:
            lines.append(StatementLine(note.issued_at, "credit", note.ref, -note.amount))

    for pay in account.payments:
        d = _day(pay.received_at)
        if d < first:
            opening = opening - pay.amount
        elif d < after:
            lines.append(StatementLine(pay.received_at, "payment", pay.ref, -pay.amount))

    lines.sort(key=_line_order)
    return Statement(account.customer.id, f"{year:04d}-{month:02d}", opening, lines)


def build_range(account, start: date, months: int) -> list[Statement]:
    """Consecutive monthly statements starting with the month of `start`."""
    out = []
    d = timeutil.month_start(start)
    for _ in range(months):
        out.append(build(account, d.year, d.month))
        d = timeutil.next_month_start(d)
    return out
