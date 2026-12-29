"""Monthly stock export for the regional food bank network (a CSV file).

    python3 -m pantry.export pantry.json stock.csv
"""

from __future__ import annotations

import csv
import sys
from pathlib import Path
from typing import TextIO

from . import store
from .models import Item

# The column order that the network's import sheet expects.
FIELDS = ["sku", "name", "qty", "unit", "expires", "location"]


def write_csv(items: list[Item], fh: TextIO) -> None:
    writer = csv.DictWriter(fh, fieldnames=FIELDS)
    writer.writeheader()
    for it in sorted(items, key=lambda it: (it.location, it.sku, it.expires)):
        writer.writerow(it.to_dict())


def main(argv: list[str] | None = None) -> int:
    argv = sys.argv[1:] if argv is None else argv
    if len(argv) != 2:
        print(__doc__, file=sys.stderr)
        return 2
    items = store.load(Path(argv[0]))
    with open(argv[1], "w", encoding="utf-8", newline="") as fh:
        write_csv(items, fh)
    return 0


if __name__ == "__main__":
    sys.exit(main())
