"""Import inspections from the paper forms (see docs/volunteers.rst).

CSV columns: hive,date,inspector,weight_lb,temp_f,queen,brood_frames,notes[,treatment]
queen is Y or N.
"""

import csv

from hivelog import store
from hivelog.model import Inspection


def _row_to_inspection(row):
    return Inspection(
        date=row["date"].strip(),
        inspector=row["inspector"].strip(),
        weight_lb=float(row["weight_lb"]),
        temp_f=float(row["temp_f"]),
        queen_seen=row["queen"].strip().upper() == "Y",
        brood_frames=int(row["brood_frames"]),
        notes=(row.get("notes") or "").strip(),
        treatment=(row.get("treatment") or "").strip(),
    )


def import_csv(path):
    """Add the rows of one CSV. Skips rows for a hive and date already in the store.
    Returns (added, skipped)."""
    hives = store.load()
    added = skipped = 0
    with open(path, newline="", encoding="utf-8") as fh:
        for row in csv.DictReader(fh):
            hive_id = row["hive"].strip()
            if hive_id not in hives:
                store.add_hive(hive_id, hive_id)
            inspection = _row_to_inspection(row)
            if any(i.date == inspection.date for i in hives[hive_id].inspections):
                skipped += 1
                continue
            store.add_inspection(hive_id, inspection)
            added += 1
    store.save()
    return added, skipped
