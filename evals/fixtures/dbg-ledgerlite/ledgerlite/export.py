"""CSV export for the accounting team."""

from __future__ import annotations

import csv
import io
from typing import Iterable

HEADER = ["number", "customer", "issue_date", "due_date", "subtotal", "discount", "tax", "total"]


def _amount(m) -> str:
    sign = "-" if m.cents < 0 else ""
    whole, frac = divmod(abs(m.cents), 100)
    return f"{sign}{whole}.{frac:02d}"


def invoices_to_csv(invoices: Iterable) -> str:
    out = io.StringIO()
    writer = csv.writer(out, lineterminator="\n")
    writer.writerow(HEADER)
    for inv in invoices:
        writer.writerow([
            inv.number,
            inv.customer.name,
            inv.issue_date().isoformat(),
            inv.due_date().isoformat(),
            _amount(inv.subtotal()),
            _amount(inv.discount_total()),
            _amount(inv.tax()),
            _amount(inv.total()),
        ])
    return out.getvalue()
