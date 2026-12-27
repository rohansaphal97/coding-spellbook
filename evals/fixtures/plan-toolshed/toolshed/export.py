"""Quarterly export for the council grant return (see docs/council_spec.rst)."""

import csv

from toolshed import storage
from toolshed.dates import format_date

COLUMNS = ["loan_ref", "tool_ref", "date_out", "date_due", "date_back"]


def _in_quarter(d, year, quarter):
    return d.year == year and (d.month - 1) // 3 + 1 == quarter


def export_quarter(year, quarter, out_path, loans_path=None):
    loans = [l for l in storage.read_loans(loans_path) if _in_quarter(l.out_date, year, quarter)]
    with open(out_path, "w", newline="", encoding="utf-8") as fh:
        writer = csv.writer(fh)
        writer.writerow(COLUMNS)
        for loan in loans:
            writer.writerow([
                loan.loan_id,
                loan.tool_id,
                format_date(loan.out_date),
                format_date(loan.due_date),
                format_date(loan.returned_date) if loan.returned_date else "",
            ])
    return len(loans)
