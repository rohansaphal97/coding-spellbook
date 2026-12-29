"""Command line: python3 -m pantry.cli <command> ..."""

from __future__ import annotations

import argparse
import sys
from datetime import date
from pathlib import Path

from . import importer, reports, stock, store


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="pantry")
    ap.add_argument("--db", type=Path, default=Path("pantry.json"))
    sub = ap.add_subparsers(dest="cmd", required=True)
    imp = sub.add_parser("import", help="add a supplier delivery file")
    imp.add_argument("file", type=Path)
    imp.add_argument("--location", default="main")
    take = sub.add_parser("take", help="take stock out, oldest expiry first")
    take.add_argument("sku")
    take.add_argument("qty", type=int)
    take.add_argument("--location", default="main")
    soon = sub.add_parser("expiring", help="list lots that expire soon")
    soon.add_argument("--days", type=int, default=3)
    args = ap.parse_args(argv)

    items = store.load(args.db)
    if args.cmd == "import":
        try:
            lots = importer.parse_delivery(args.file.read_text(encoding="utf-8"), args.location)
        except importer.BadRow as exc:
            print(f"{args.file}: {exc}", file=sys.stderr)
            return 1
        for lot in lots:
            items = stock.add_stock(items, lot)
        store.save(args.db, items)
        print(f"imported {len(lots)} lots")
    elif args.cmd == "take":
        try:
            items = stock.remove_stock(items, args.sku, args.qty, args.location)
        except stock.InsufficientStock as exc:
            print(exc, file=sys.stderr)
            return 1
        store.save(args.db, items)
    elif args.cmd == "expiring":
        for it in reports.expiring_soon(items, date.today(), args.days):
            print(reports.format_item(it))
    return 0


if __name__ == "__main__":
    sys.exit(main())
