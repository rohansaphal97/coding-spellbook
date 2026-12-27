#!/usr/bin/env python3
"""Self-service kiosk at the Main desk (runs on the kiosk box, which has no network).

A member scans their card, types today's date on the keypad (the box has no clock battery),
then scans the tools they take. The kiosk prints a receipt and appends one row per tool to
kiosk_loans.csv (member_id,tool_id,date). A volunteer copies that file to the desk PC each
week and runs `toolshed import-kiosk`.

The kiosk knows the members from members_snapshot.txt (member_id|tier), which a volunteer
copies onto the box with the monthly update (see tools/make_kiosk_snapshot.py).
"""

import csv
import os
import sys
from datetime import datetime, timedelta

HERE = os.path.dirname(os.path.abspath(__file__))
SNAPSHOT = os.path.join(HERE, "members_snapshot.txt")
BLOCKED = os.path.join(HERE, "blocked.txt")
LOG = os.path.join(HERE, "kiosk_loans.csv")

DUE_AFTER_DAYS = 14
MAX_TOOLS_PER_VISIT = 3
DATE_INPUT = "%d/%m/%Y"


class KioskError(Exception):
    pass


def load_snapshot(path=SNAPSHOT):
    members = {}
    if not os.path.exists(path):
        return members
    with open(path, encoding="utf-8") as fh:
        for line in fh:
            line = line.strip()
            if line and not line.startswith("#"):
                member_id, tier = line.split("|")
                members[member_id] = tier
    return members


def load_blocked(path=BLOCKED):
    if not os.path.exists(path):
        return set()
    with open(path, encoding="utf-8") as fh:
        return {l.strip() for l in fh if l.strip()}


def read_date(text):
    try:
        return datetime.strptime(text.strip(), DATE_INPUT).date()
    except ValueError:
        raise KioskError("please type the date as DD/MM/YYYY") from None


def check_visit(member_id, tool_ids, members, blocked):
    if member_id not in members:
        raise KioskError("card not known - please go to the desk")
    if member_id in blocked:
        raise KioskError("please see a volunteer at the desk")
    if not tool_ids:
        raise KioskError("no tools scanned")
    if len(tool_ids) > MAX_TOOLS_PER_VISIT:
        raise KioskError(f"at most {MAX_TOOLS_PER_VISIT} tools per visit")
    if len(set(tool_ids)) != len(tool_ids):
        raise KioskError("a tool was scanned twice")


def receipt(member_id, tool_ids, day):
    due = day + timedelta(days=DUE_AFTER_DAYS)
    lines = ["TOOLSHED KIOSK", f"Member: {member_id}", f"Date:   {day.strftime(DATE_INPUT)}"]
    lines += [f"  {t}" for t in tool_ids]
    lines.append(f"Due back: {due.strftime(DATE_INPUT)}")
    return "\n".join(lines)


def record_visit(member_id, tool_ids, day, log=LOG):
    new = not os.path.exists(log)
    with open(log, "a", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh)
        if new:
            w.writerow(["member_id", "tool_id", "date"])
        for t in tool_ids:
            w.writerow([member_id, t, day.strftime(DATE_INPUT)])


def visit(member_id, date_text, tool_ids, members=None, blocked=None, log=LOG):
    members = load_snapshot() if members is None else members
    blocked = load_blocked() if blocked is None else blocked
    day = read_date(date_text)
    check_visit(member_id, tool_ids, members, blocked)
    record_visit(member_id, tool_ids, day, log)
    return receipt(member_id, tool_ids, day)


def main():
    print("Scan your card")
    member_id = input().strip()
    print("Type today's date (DD/MM/YYYY)")
    date_text = input()
    print("Scan the tools, then an empty line")
    tools = []
    while True:
        t = input().strip()
        if not t:
            break
        tools.append(t)
    try:
        print(visit(member_id, date_text, tools))
    except KioskError as exc:
        print(f"Sorry: {exc}")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
