#!/usr/bin/env python3
"""Turn the secretary's spreadsheet export into a forms CSV for `hivelog import`.

The spreadsheet program on the office laptop saves with ';' between fields and a decimal
comma. Its header is:

    Hive;Date;Inspector;Weight (lb);Temp (F);Queen;Frames;Treatment;Notes

Usage: sheet_to_csv.py IN.csv OUT.csv
"""

import csv
import sys

MAP = {
    "Hive": "hive",
    "Date": "date",
    "Inspector": "inspector",
    "Weight (lb)": "weight_lb",
    "Temp (F)": "temp_f",
    "Queen": "queen",
    "Frames": "brood_frames",
    "Treatment": "treatment",
    "Notes": "notes",
}
OUT = ["hive", "date", "inspector", "weight_lb", "temp_f", "queen", "brood_frames", "notes", "treatment"]


def _num(text):
    return text.strip().replace(",", ".")


def convert(rows):
    for row in rows:
        rec = {MAP[k]: (v or "").strip() for k, v in row.items() if k in MAP}
        rec["weight_lb"] = _num(rec["weight_lb"])
        rec["temp_f"] = _num(rec["temp_f"])
        d, m, y = rec["date"].split(".")
        rec["date"] = f"{y}-{int(m):02d}-{int(d):02d}"
        yield rec


def main(argv):
    with open(argv[1], newline="", encoding="utf-8") as src:
        rows = list(convert(csv.DictReader(src, delimiter=";")))
    with open(argv[2], "w", newline="", encoding="utf-8") as dst:
        w = csv.DictWriter(dst, fieldnames=OUT)
        w.writeheader()
        w.writerows(rows)
    print(f"{len(rows)} rows")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
