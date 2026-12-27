#!/usr/bin/env python3
"""Lend a whole workshop kit to the member who runs a repair-cafe or workshop event.

Usage: bulk_lend.py MEMBER_ID KIT_CODE [DD/MM/YYYY]

All tools of the kit go out on one loan each, to the organiser, for EVENT_DAYS days
(docs/committee_rules.rst, "Events").
"""

import os
import sys
from datetime import timedelta

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))

from toolshed import audit, catalog, members, storage  # noqa: E402
from toolshed.dates import parse_date, today  # noqa: E402

EVENT_DAYS = 7


def lend_kit(member_id, kit, day):
    members.load_member(member_id)
    tools = catalog.kit_tools(kit)
    if not tools:
        raise SystemExit(f"no tools in kit {kit}")
    loans = storage.read_loans()
    out = {l.tool_id for l in loans if l.is_open}
    missing = [t.tool_id for t in tools if t.tool_id in out or not t.lendable]
    if missing:
        raise SystemExit("not available: " + ", ".join(missing))
    made = []
    for tool in tools:
        loan = storage.Loan(storage.next_loan_id(loans), member_id, tool.tool_id, day,
                            day + timedelta(days=EVENT_DAYS))
        storage.append_loan(loan)
        audit.record("kit", loan.loan_id, member_id, tool.tool_id)
        loans.append(loan)
        made.append(loan)
    return made


def main(argv):
    member_id, kit = argv[1], argv[2]
    day = parse_date(argv[3]) if len(argv) > 3 else today()
    for loan in lend_kit(member_id, kit, day):
        print(f"{loan.loan_id} {loan.tool_id}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
