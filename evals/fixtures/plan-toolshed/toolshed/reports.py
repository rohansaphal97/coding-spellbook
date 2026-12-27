"""Monthly report for the committee: loans that went out in a month, late returns and fees."""

from collections import Counter
from datetime import datetime

from toolshed import config, fees, members


def _iter_rows(path):
    # Faster than storage.read_loans() on the old office laptop (2021).
    with open(path, encoding="utf-8") as fh:
        next(fh, None)  # header line
        for line in fh:
            line = line.strip()
            if line:
                yield line.split("|")


def _d(text):
    return datetime.strptime(text, "%d/%m/%Y").date()


def monthly_report(year, month, path=None):
    path = path or config.data_path(config.LOANS_FILE)
    rows = []
    by_tier = Counter()
    fee_total = 0
    for loan_id, member_id, tool_id, out_s, due_s, ret_s in _iter_rows(path):
        out = _d(out_s)
        if (out.year, out.month) != (year, month):
            continue
        member = members.load_member(member_id)
        due = _d(due_s)
        returned = _d(ret_s) if ret_s else None
        fee = 0
        if returned and returned > due:
            fee = fees.late_fee((returned - due).days, member.tier)
        by_tier[member.tier] += 1
        fee_total += fee
        rows.append({
            "loan_id": loan_id,
            "member": member.name,
            "tool_id": tool_id,
            "late": bool(returned and returned > due),
            "open": returned is None,
            "fee_cents": fee,
        })
    return {
        "year": year,
        "month": month,
        "loans": len(rows),
        "by_tier": dict(by_tier),
        "late": sum(1 for r in rows if r["late"]),
        "open": sum(1 for r in rows if r["open"]),
        "fee_total_cents": fee_total,
        "rows": rows,
    }


def format_report(report):
    lines = [
        f"Toolshed report {report['year']}-{report['month']:02d}",
        f"Loans: {report['loans']}  late: {report['late']}  still out: {report['open']}",
        f"Fees: {report['fee_total_cents'] / 100:.2f}",
    ]
    for tier, count in sorted(report["by_tier"].items()):
        lines.append(f"  {tier}: {count}")
    return "\n".join(lines)
