"""The loans file.

loans.db is a text file. The first line is a header with the format version. Each other
line is one loan:

    loan_id|member_id|tool_id|out_date|due_date|returned_date

returned_date is empty while the tool is still out.
"""

import os
from dataclasses import dataclass
from typing import Optional
from datetime import date

from toolshed import config
from toolshed.dates import format_date, parse_date

HEADER = "#toolshed-loans v1"
FIELDS = ("loan_id", "member_id", "tool_id", "out_date", "due_date", "returned_date")


class StorageError(Exception):
    pass


@dataclass
class Loan:
    loan_id: str
    member_id: str
    tool_id: str
    out_date: date
    due_date: date
    returned_date: Optional[date] = None

    @property
    def is_open(self):
        return self.returned_date is None


def _default_path():
    return config.data_path(config.LOANS_FILE)


def _parse(parts, line_no):
    if len(parts) != len(FIELDS):
        raise StorageError(f"line {line_no}: expected {len(FIELDS)} fields, got {len(parts)}")
    loan_id, member_id, tool_id, out_s, due_s, ret_s = parts
    try:
        returned = parse_date(ret_s) if ret_s else None
        return Loan(loan_id, member_id, tool_id, parse_date(out_s), parse_date(due_s), returned)
    except ValueError as exc:
        raise StorageError(f"line {line_no}: bad date: {exc}") from exc


def _format(loan):
    returned = format_date(loan.returned_date) if loan.returned_date else ""
    return "|".join([loan.loan_id, loan.member_id, loan.tool_id,
                     format_date(loan.out_date), format_date(loan.due_date), returned])


def read_loans(path=None):
    path = path or _default_path()
    if not os.path.exists(path):
        return []
    with open(path, encoding="utf-8") as fh:
        lines = fh.read().splitlines()
    if not lines:
        return []
    if lines[0] != HEADER:
        raise StorageError(f"unsupported loans file header: {lines[0]!r}")
    loans = []
    for line_no, line in enumerate(lines[1:], start=2):
        if line.strip():
            loans.append(_parse(line.split("|"), line_no))
    return loans


def append_loan(loan, path=None):
    path = path or _default_path()
    new_file = not os.path.exists(path) or os.path.getsize(path) == 0
    with open(path, "a", encoding="utf-8") as fh:
        if new_file:
            fh.write(HEADER + "\n")
        fh.write(_format(loan) + "\n")


def rewrite_loans(loans, path=None):
    """Replace the whole file. Writes a temp file first so a crash cannot leave half a file."""
    path = path or _default_path()
    tmp = f"{path}.tmp"
    with open(tmp, "w", encoding="utf-8") as fh:
        fh.write(HEADER + "\n")
        for loan in loans:
            fh.write(_format(loan) + "\n")
    os.replace(tmp, path)


def next_loan_id(loans):
    highest = max((int(l.loan_id[1:]) for l in loans), default=0)
    return f"L{highest + 1:05d}"
