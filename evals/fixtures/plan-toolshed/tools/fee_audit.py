#!/usr/bin/env python3
"""Yearly fee audit for the treasurer (deploy/crontab.office).

Recomputes the late fee of every loan returned in the past year from the loans file and the
fee table, so the treasurer can compare it with the cash book. Writes a CSV.

Usage: fee_audit.py LOANS_FILE MEMBERS_FILE FEES_INI OUT_CSV [YEAR]

It runs on the office PC from the tools folder on the share, with whatever Python that PC
has, so it uses only the standard library and does not import toolshed.
"""

import configparser
import csv
import sys
from datetime import date

GRACE_DAYS = 2
MAX_FEE_CENTS = 2500


def to_date(text):
    day, month, year = text.split("/")
    return date(int(year), int(month), int(day))


def read_tiers(members_file):
    tiers = {}
    with open(members_file, encoding="utf-8") as fh:
        for row in csv.reader(fh, delimiter="|"):
            if not row or row[0].startswith("#"):
                continue
            tiers[row[0].strip()] = (row[3].strip().lower() if len(row) > 3 else "") or "basic"
    return tiers


def read_table(fees_ini):
    parser = configparser.ConfigParser()
    parser.read(fees_ini, encoding="utf-8")
    table = {"basic": 50, "plus": 25}
    if parser.has_section("per_day_cents"):
        table.update({k: int(v) for k, v in parser.items("per_day_cents")})
    return table


def audit(loans_file, tiers, table, year):
    rows = []
    with open(loans_file, encoding="utf-8") as fh:
        reader = csv.reader(fh, delimiter="|")
        next(reader, None)
        for row in reader:
            if len(row) != 6 or not row[5]:
                continue
            loan_id, member_id, tool_id, _out, due_s, ret_s = row
            due, returned = to_date(due_s), to_date(ret_s)
            if returned.year != year:
                continue
            late = max(0, (returned - due).days - GRACE_DAYS)
            tier = tiers.get(member_id, "basic")
            fee = min(late * table.get(tier, table["basic"]), MAX_FEE_CENTS)
            rows.append([loan_id, member_id, tier, due_s, ret_s, fee])
    return rows


def main(argv):
    loans_file, members_file, fees_ini, out_csv = argv[1:5]
    year = int(argv[5]) if len(argv) > 5 else date.today().year - 1
    rows = audit(loans_file, read_tiers(members_file), read_table(fees_ini), year)
    with open(out_csv, "w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh)
        w.writerow(["loan_id", "member_id", "tier", "due", "returned", "fee_cents"])
        w.writerows(rows)
    print(f"{len(rows)} returned loans, {sum(r[5] for r in rows) / 100:.2f} in fees")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
