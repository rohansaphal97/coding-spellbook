#!/usr/bin/env python3
"""Send again the records of a date range to the co-op.

The co-op lost a month of uploads in 2025 and asked members to send them again. Run from
the repository folder:

    python3 tools/coop_resend.py 2025-04-01 2025-04-30

It writes one file per hive into the outbox, outbox/resend-<hive>-<from>-<to>.json, and
does not touch sync_state.json.
"""

import json
import os
import sys
from dataclasses import asdict

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))

from hivelog import config, store  # noqa: E402

SKIP = {"treatment"}


def records_between(start, end):
    out = {}
    for hive_id, hive in sorted(store.load().items()):
        rows = [i for i in hive.inspections if start <= i.date <= end]
        if rows:
            out[hive_id] = sorted(rows, key=lambda i: i.date)
    return out


def main(argv):
    start, end = argv[1], argv[2]
    os.makedirs(config.OUTBOX_DIR, exist_ok=True)
    n = 0
    for hive_id, rows in records_between(start, end).items():
        payload = {
            "format": "coop-v1",
            "apiary": config.APIARY_CODE,
            "records": [{"hive": hive_id, **{k: v for k, v in asdict(i).items() if k not in SKIP}}
                        for i in rows],
        }
        path = os.path.join(config.OUTBOX_DIR, f"resend-{hive_id}-{start}-{end}.json")
        with open(path, "w", encoding="utf-8") as fh:
            json.dump(payload, fh, indent=1)
        n += 1
    print(f"wrote {n} files")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
