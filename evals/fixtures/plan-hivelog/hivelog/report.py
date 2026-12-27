"""Season report and the multi-year weight trend for the annual general meeting."""

from collections import defaultdict
from statistics import mean

from hivelog import harvest, store, weather


def season_report(year):
    """Per hive: inspections, mean weight, queen seen, doubtful probe readings, honey harvested."""
    out = {}
    station = weather.read_station()
    honey = harvest.season_totals(year)
    for hive_id, hive in sorted(store.load().items()):
        rows = [i for i in hive.inspections if i.date.startswith(f"{year}-")]
        if not rows:
            continue
        out[hive_id] = {
            "name": hive.name,
            "inspections": len(rows),
            "mean_weight_lb": round(mean(i.weight_lb for i in rows), 1),
            "queen_seen_pct": round(100 * sum(i.queen_seen for i in rows) / len(rows)),
            "max_brood_frames": max(i.brood_frames for i in rows),
            "doubtful_probe": sum(1 for i in weather.doubtful_readings(hive, station) if i in rows),
            "honey_kg": honey.get(hive_id, 0.0),
        }
    return out


def weight_trend(hive_id):
    """Mean weight per year for one hive, from its first inspection to its latest."""
    by_year = defaultdict(list)
    for i in store.get_hive(hive_id).inspections:
        by_year[int(i.date[:4])].append(i.weight_lb)
    return {year: round(mean(ws), 1) for year, ws in sorted(by_year.items())}


def format_season(report, year):
    lines = [f"Season {year}"]
    for hive_id, r in report.items():
        lines.append(f"{hive_id} {r['name']}: {r['inspections']} inspections, "
                     f"mean {r['mean_weight_lb']} lb, queen seen {r['queen_seen_pct']}%, "
                     f"honey {r['honey_kg']} kg")
        if r["doubtful_probe"]:
            lines.append(f"    {r['doubtful_probe']} probe reading(s) below the air temperature")
    return "\n".join(lines)


def format_trend(hive_id, trend):
    lines = [f"Weight trend for {hive_id}"]
    for year, w in trend.items():
        lines.append(f"  {year}: {w} lb  " + "#" * int(w // 5))
    return "\n".join(lines)
