"""Yearly numbers for the annual general meeting."""

from collections import Counter

from toolshed import catalog, storage


def year_stats(year, loans_path=None, tools_path=None):
    loans = [l for l in storage.read_loans(loans_path) if l.out_date.year == year]
    tools = {t.tool_id: t for t in catalog.list_tools(tools_path)}
    by_category = Counter(tools[l.tool_id].category if l.tool_id in tools else "unknown" for l in loans)
    members = {l.member_id for l in loans}
    days = [(l.returned_date - l.out_date).days for l in loans if l.returned_date]
    return {
        "year": year,
        "loans": len(loans),
        "members": len(members),
        "by_category": dict(by_category),
        "mean_days_out": round(sum(days) / len(days), 1) if days else 0.0,
        "top_tools": Counter(l.tool_id for l in loans).most_common(5),
    }


def format_stats(s):
    lines = [f"Toolshed {s['year']}: {s['loans']} loans to {s['members']} members",
             f"Mean days out: {s['mean_days_out']}"]
    for cat, n in sorted(s["by_category"].items()):
        lines.append(f"  {cat}: {n}")
    lines.append("Most borrowed: " + ", ".join(f"{t} ({n})" for t, n in s["top_tools"]))
    return "\n".join(lines)
