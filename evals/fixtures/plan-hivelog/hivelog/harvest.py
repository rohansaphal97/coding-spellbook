"""Honey harvest records: data/harvest.csv.

    date,hive,kg,batch

The extraction room scale is digital and shows kilograms. One row per hive per extraction;
batch is the jar batch code printed on the labels (for example 2026-01).
"""

import csv
import os
from collections import defaultdict

from hivelog import config

COLUMNS = ["date", "hive", "kg", "batch"]


def _path():
    return config.data_path(config.HARVEST_FILE)


def read_harvests(path=None):
    path = path or _path()
    if not os.path.exists(path):
        return []
    with open(path, newline="", encoding="utf-8") as fh:
        return [dict(r, kg=float(r["kg"])) for r in csv.DictReader(fh)]


def add_harvest(date, hive_id, kg, batch, path=None):
    if kg <= 0:
        raise ValueError("kg must be positive")
    path = path or _path()
    new = not os.path.exists(path)
    with open(path, "a", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh)
        if new:
            w.writerow(COLUMNS)
        w.writerow([date, hive_id, f"{kg:.2f}", batch])


def season_totals(year, path=None):
    """{hive_id: kg} for one year."""
    totals = defaultdict(float)
    for r in read_harvests(path):
        if r["date"].startswith(f"{year}-"):
            totals[r["hive"]] += r["kg"]
    return {h: round(kg, 2) for h, kg in sorted(totals.items())}


def batch_label(batch, path=None):
    """Text for the jar label: which hives the batch came from and its weight."""
    rows = [r for r in read_harvests(path) if r["batch"] == batch]
    if not rows:
        raise KeyError(f"no batch {batch}")
    hives = ", ".join(sorted({r["hive"] for r in rows}))
    return f"Batch {batch} - hives {hives} - {sum(r['kg'] for r in rows):.1f} kg extracted"
