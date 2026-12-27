#!/usr/bin/env python3
"""Print a plan of the apiary for the volunteers' notice board.

data/positions.csv holds where each hive stands: hive,row,col (row 0 is nearest the gate).
Each cell shows the hive id and the colour of its current queen.

Usage: python3 tools/apiary_map.py
"""

import csv
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))

from hivelog import config, queens  # noqa: E402


def read_positions(path=None):
    path = path or config.data_path("positions.csv")
    with open(path, newline="", encoding="utf-8") as fh:
        return {r["hive"]: (int(r["row"]), int(r["col"])) for r in csv.DictReader(fh)}


def render(positions):
    if not positions:
        return "(no hives)"
    rows = max(r for r, _ in positions.values()) + 1
    cols = max(c for _, c in positions.values()) + 1
    grid = [["   .    " for _ in range(cols)] for _ in range(rows)]
    for hive_id, (r, c) in positions.items():
        q = queens.current_queen(hive_id)
        grid[r][c] = f"{hive_id}:{(q or {}).get('colour', '?')[:3]:<3} "
    lines = ["".join(row) for row in reversed(grid)]
    lines.append("--- gate ---")
    return "\n".join(lines)


def main():
    print(render(read_positions()))
    return 0


if __name__ == "__main__":
    sys.exit(main())
