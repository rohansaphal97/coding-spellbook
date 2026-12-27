"""Command line: python3 -m hivelog.cli <command> ..."""

import argparse
import sys
from datetime import date

from hivelog import alerts, backup, harvest, importer, report, store, sync, vetexport
from hivelog.model import Inspection


def _cmd_inspect(args):
    store.add_inspection(args.hive, Inspection(
        date=args.date or date.today().isoformat(),
        inspector=args.inspector,
        weight_lb=args.weight_lb,
        temp_f=args.temp_f,
        queen_seen=args.queen,
        brood_frames=args.brood_frames,
        notes=args.notes,
        treatment=args.treatment,
    ))
    store.save()
    for msg in alerts.new_alerts():
        print("ALERT", msg)


def _cmd_import(args):
    added, skipped = importer.import_csv(args.csv)
    print(f"added {added}, skipped {skipped}")
    for msg in alerts.new_alerts():
        print("ALERT", msg)


def _cmd_season(args):
    print(report.format_season(report.season_report(args.year), args.year))


def _cmd_trend(args):
    print(report.format_trend(args.hive, report.weight_trend(args.hive)))


def _cmd_sync(args):
    for path in sync.write_outbox():
        print("wrote", path)


def _cmd_backup(args):
    print("wrote", backup.make_backup())
    for name in backup.prune():
        print("removed", name)


def _cmd_medicines(args):
    n = vetexport.write_medicine_record(args.year, args.out)
    print(f"wrote {n} treatments to {args.out}")


def _cmd_harvest(args):
    store.get_hive(args.hive)
    harvest.add_harvest(args.date, args.hive, args.kg, args.batch)


def _cmd_label(args):
    print(harvest.batch_label(args.batch))


def _cmd_add_hive(args):
    store.add_hive(args.hive, args.name)
    store.save()


def build_parser():
    p = argparse.ArgumentParser(prog="hivelog")
    sub = p.add_subparsers(dest="command", required=True)
    i = sub.add_parser("inspect")
    i.add_argument("hive"); i.add_argument("inspector")
    i.add_argument("weight_lb", type=float); i.add_argument("temp_f", type=float)
    i.add_argument("brood_frames", type=int)
    i.add_argument("--queen", action="store_true"); i.add_argument("--date"); i.add_argument("--notes", default="")
    i.add_argument("--treatment", default="")
    i.set_defaults(func=_cmd_inspect)
    im = sub.add_parser("import"); im.add_argument("csv"); im.set_defaults(func=_cmd_import)
    s = sub.add_parser("season"); s.add_argument("year", type=int); s.set_defaults(func=_cmd_season)
    t = sub.add_parser("trend"); t.add_argument("hive"); t.set_defaults(func=_cmd_trend)
    sub.add_parser("sync").set_defaults(func=_cmd_sync)
    a = sub.add_parser("add-hive"); a.add_argument("hive"); a.add_argument("name"); a.set_defaults(func=_cmd_add_hive)
    sub.add_parser("backup").set_defaults(func=_cmd_backup)
    m = sub.add_parser("medicines"); m.add_argument("year", type=int); m.add_argument("out")
    m.set_defaults(func=_cmd_medicines)
    h = sub.add_parser("harvest"); h.add_argument("hive"); h.add_argument("date"); h.add_argument("kg", type=float)
    h.add_argument("batch"); h.set_defaults(func=_cmd_harvest)
    lb = sub.add_parser("label"); lb.add_argument("batch"); lb.set_defaults(func=_cmd_label)
    return p


def main(argv=None):
    args = build_parser().parse_args(argv)
    try:
        args.func(args)
    except (store.StoreError, ValueError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
