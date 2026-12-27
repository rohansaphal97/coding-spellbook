"""Per-station summaries."""

from __future__ import annotations

from typing import Iterable


def summarize(readings: Iterable) -> list[dict]:
    """One row per (station key, metric): display name, count, min, max, mean. Sorted by name."""
    groups: dict[tuple[str, str], dict] = {}
    for r in readings:
        g = groups.get((r.station, r.metric))
        if g is None:
            g = groups[(r.station, r.metric)] = {
                "station": r.station_name, "metric": r.metric, "unit": r.unit,
                "count": 0, "min": r.value, "max": r.value, "sum": 0.0,
            }
        g["count"] += 1
        g["sum"] += r.value
        g["min"] = min(g["min"], r.value)
        g["max"] = max(g["max"], r.value)
    rows = []
    for (key, metric), g in groups.items():
        rows.append({"key": key, "station": g["station"], "metric": metric, "unit": g["unit"],
                     "count": g["count"], "min": g["min"], "max": g["max"],
                     "mean": round(g["sum"] / g["count"], 3)})
    rows.sort(key=lambda row: (row["key"], row["metric"]))
    return rows


def format_table(rows: list[dict]) -> str:
    lines = [f"{'station':<20} {'metric':<12} {'count':>6} {'mean':>8}"]
    for row in rows:
        lines.append(f"{row['station']:<20} {row['metric']:<12} {row['count']:>6} {row['mean']:>8.2f}")
    return "\n".join(lines)
