"""Command line for the front desk: python3 -m toolshed.cli <command> ..."""

import argparse
import sys

from toolshed import catalog, export, importer, loans, members, notices, reports, reservations, stats
from toolshed.dates import format_date, parse_date


def _cmd_checkout(args):
    tool = catalog.get_tool(args.tool)
    if not tool.lendable:
        raise loans.LoanError(f"tool {tool.tool_id} is {tool.status}")
    loan = loans.checkout(args.member, args.tool)
    print(notices.loan_slip(loan))


def _cmd_renew(args):
    loan = loans.renew(args.tool)
    print(f"{loan.loan_id}: {loan.tool_id} now due {format_date(loan.due_date)}")


def _cmd_reserve(args):
    res = reservations.reserve(args.member, args.tool, parse_date(args.pickup))
    print(f"{res.res_id}: {res.tool_id} kept for {res.member_id} on {format_date(res.pickup)}")


def _cmd_collect(args):
    loan = reservations.fulfil(args.res_id)
    print(notices.loan_slip(loan))


def _cmd_letters(args):
    for loan in loans.overdue_loans():
        print(notices.overdue_letter(loan, members.load_member(loan.member_id)))
        print("-" * 60)


def _cmd_stats(args):
    print(stats.format_stats(stats.year_stats(args.year)))


def _cmd_tool_status(args):
    tool = catalog.set_status(args.tool, args.status)
    print(f"{tool.tool_id}: {tool.status}")


def _cmd_return(args):
    loan, fee = loans.return_tool(args.tool)
    msg = f"{loan.loan_id} returned"
    if fee:
        msg += f", late fee {fee / 100:.2f}"
    print(msg)


def _cmd_overdue(args):
    for loan in loans.overdue_loans():
        print(f"{loan.loan_id} {loan.member_id} {loan.tool_id} due {format_date(loan.due_date)}")


def _cmd_report(args):
    print(reports.format_report(reports.monthly_report(args.year, args.month)))


def _cmd_export(args):
    n = export.export_quarter(args.year, args.quarter, args.out)
    print(f"wrote {n} loans to {args.out}")


def _cmd_import(args):
    added = importer.import_kiosk_csv(args.csv)
    print(f"imported {len(added)} kiosk loans")


def _cmd_add_member(args):
    m = members.add_member(args.id, args.name, args.email, args.tier)
    print(f"added {m.member_id} ({m.tier})")


def build_parser():
    p = argparse.ArgumentParser(prog="toolshed")
    sub = p.add_subparsers(dest="command", required=True)
    c = sub.add_parser("checkout"); c.add_argument("member"); c.add_argument("tool")
    c.set_defaults(func=_cmd_checkout)
    r = sub.add_parser("return"); r.add_argument("tool"); r.set_defaults(func=_cmd_return)
    sub.add_parser("overdue").set_defaults(func=_cmd_overdue)
    rp = sub.add_parser("report"); rp.add_argument("year", type=int); rp.add_argument("month", type=int)
    rp.set_defaults(func=_cmd_report)
    e = sub.add_parser("export"); e.add_argument("year", type=int); e.add_argument("quarter", type=int)
    e.add_argument("out"); e.set_defaults(func=_cmd_export)
    i = sub.add_parser("import-kiosk"); i.add_argument("csv"); i.set_defaults(func=_cmd_import)
    a = sub.add_parser("add-member"); a.add_argument("id"); a.add_argument("name"); a.add_argument("email")
    a.add_argument("--tier", default="basic"); a.set_defaults(func=_cmd_add_member)
    rn = sub.add_parser("renew"); rn.add_argument("tool"); rn.set_defaults(func=_cmd_renew)
    rs = sub.add_parser("reserve"); rs.add_argument("member"); rs.add_argument("tool")
    rs.add_argument("pickup", help="DD/MM/YYYY"); rs.set_defaults(func=_cmd_reserve)
    co = sub.add_parser("collect"); co.add_argument("res_id"); co.set_defaults(func=_cmd_collect)
    sub.add_parser("letters").set_defaults(func=_cmd_letters)
    st = sub.add_parser("stats"); st.add_argument("year", type=int); st.set_defaults(func=_cmd_stats)
    ts = sub.add_parser("tool-status"); ts.add_argument("tool"); ts.add_argument("status")
    ts.set_defaults(func=_cmd_tool_status)
    return p


def main(argv=None):
    args = build_parser().parse_args(argv)
    try:
        args.func(args)
    except (KeyError, ValueError, loans.LoanError, reservations.ReservationError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
