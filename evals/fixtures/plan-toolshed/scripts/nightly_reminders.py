#!/usr/bin/env python3
"""Nightly reminder job (deploy/crontab.mailhost).

It writes one .eml file per reminder into the outbox folder; the mail host sends them.

Usage: nightly_reminders.py DATA_DIR OUTBOX_DIR [YYYY-MM-DD]
"""

import os
import sys
from datetime import date, datetime, timedelta


def read_members(data_dir):
    emails = {}
    with open(os.path.join(data_dir, "members.db"), encoding="utf-8") as fh:
        for line in fh:
            if line.startswith("#") or not line.strip():
                continue
            parts = [p.strip() for p in line.rstrip("\n").split("|")]
            emails[parts[0]] = (parts[1], parts[2])
    return emails


def due_reminders(data_dir, today):
    tomorrow = today + timedelta(days=1)
    out = []
    with open(os.path.join(data_dir, "loans.db"), encoding="utf-8") as fh:
        for line in fh:
            if line.startswith("#") or not line.strip():
                continue
            loan_id, member_id, tool_id, _out, due_s, ret_s = line.rstrip("\n").split("|")
            if ret_s:
                continue
            due = datetime.strptime(due_s, "%d/%m/%Y").date()
            if due == tomorrow:
                out.append((loan_id, member_id, tool_id, "due tomorrow", due_s))
            elif due < today:
                out.append((loan_id, member_id, tool_id, "overdue", due_s))
    return out


def write_outbox(outbox, reminders, members):
    os.makedirs(outbox, exist_ok=True)
    for loan_id, member_id, tool_id, kind, due_s in reminders:
        name, email = members.get(member_id, ("member", ""))
        if not email:
            continue
        body = (f"To: {email}\nSubject: Toolshed: {tool_id} {kind}\n\n"
                f"Hello {name},\n\nThe tool {tool_id} (loan {loan_id}) was due on {due_s}.\n")
        with open(os.path.join(outbox, f"{loan_id}.eml"), "w", encoding="utf-8") as fh:
            fh.write(body)


def main(argv):
    data_dir, outbox = argv[1], argv[2]
    today = date.fromisoformat(argv[3]) if len(argv) > 3 else date.today()
    reminders = due_reminders(data_dir, today)
    write_outbox(outbox, reminders, read_members(data_dir))
    print(f"{len(reminders)} reminders")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
