"""Audit log: one line per desk action, kept in audit.log in the data folder.

    2026-03-02T10:15:00 checkout L00001 M001 T-DRILL-01

The treasurer uses it to answer questions about fees. Timestamps are local time.
"""

import os
from datetime import datetime

from toolshed import config


def _path():
    return config.data_path(config.AUDIT_FILE)


def record(action, loan_id, member_id, tool_id, when=None):
    when = when or datetime.now().replace(microsecond=0)
    line = f"{when.isoformat()} {action} {loan_id} {member_id} {tool_id}\n"
    with open(_path(), "a", encoding="utf-8") as fh:
        fh.write(line)


def entries(path=None):
    path = path or _path()
    if not os.path.exists(path):
        return []
    out = []
    with open(path, encoding="utf-8") as fh:
        for line in fh:
            parts = line.split()
            if len(parts) == 5:
                out.append(tuple(parts))
    return out


def count(action, loan_id):
    return sum(1 for e in entries() if e[1] == action and e[2] == loan_id)
