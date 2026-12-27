#!/usr/bin/env python3
"""Make the kiosk's members_snapshot.txt and blocked.txt for the monthly kiosk update.

Usage: make_kiosk_snapshot.py DATA_DIR OUT_DIR

A member is blocked at the kiosk while they have a tool more than 30 days overdue.
"""

import os
import sys
from datetime import date

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))

from toolshed import config, loans, members  # noqa: E402

BLOCK_AFTER_DAYS = 30


def main(argv):
    data_dir, out_dir = argv[1], argv[2]
    config.DATA_DIR = data_dir
    os.makedirs(out_dir, exist_ok=True)
    with open(os.path.join(out_dir, "members_snapshot.txt"), "w", encoding="utf-8") as fh:
        fh.write("# member_id|tier\n")
        for m in members.list_members():
            fh.write(f"{m.member_id}|{m.tier}\n")
    today = date.today()
    blocked = sorted({l.member_id for l in loans.overdue_loans(today)
                      if (today - l.due_date).days > BLOCK_AFTER_DAYS})
    with open(os.path.join(out_dir, "blocked.txt"), "w", encoding="utf-8") as fh:
        fh.write("".join(f"{m}\n" for m in blocked))
    print(f"snapshot written to {out_dir} ({len(blocked)} blocked)")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
