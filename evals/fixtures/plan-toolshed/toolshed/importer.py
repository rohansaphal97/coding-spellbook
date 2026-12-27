"""Import loans that the self-service kiosk recorded while it was offline.

The kiosk saves a CSV with the columns member_id,tool_id,date (see kiosk/kiosk_app.py).
"""

import csv
from datetime import timedelta

from toolshed import config, storage
from toolshed.dates import parse_date


def import_kiosk_csv(csv_path):
    """Append one loan per kiosk row. Returns the new loans."""
    loans = storage.read_loans()
    added = []
    with open(csv_path, newline="", encoding="utf-8") as fh:
        for row in csv.DictReader(fh):
            out = parse_date(row["date"])
            loan = storage.Loan(
                loan_id=storage.next_loan_id(loans),
                member_id=row["member_id"].strip(),
                tool_id=row["tool_id"].strip(),
                out_date=out,
                due_date=out + timedelta(days=config.LOAN_DAYS),
            )
            storage.append_loan(loan)
            loans.append(loan)
            added.append(loan)
    return added
