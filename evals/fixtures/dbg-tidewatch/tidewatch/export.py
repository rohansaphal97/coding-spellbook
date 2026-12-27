"""Nightly CSV export: walks every page of the readings API, as an external client would."""

from __future__ import annotations

import csv
import io

from . import api
from .store import ReadingStore

HEADER = ["station", "ts", "metric", "value", "unit"]


def iter_all(store: ReadingStore, page_size: int = 200, station=None):
    params = {"limit": str(page_size)}
    if station:
        params["station"] = station
    while True:
        resp = api.list_readings(store, params)
        yield from resp["items"]
        if not resp["next_cursor"]:
            return
        params = dict(params, cursor=resp["next_cursor"])


def export_csv(store: ReadingStore, page_size: int = 200) -> str:
    out = io.StringIO()
    writer = csv.writer(out, lineterminator="\n")
    writer.writerow(HEADER)
    for item in iter_all(store, page_size):
        writer.writerow([item["station"], item["ts"], item["metric"], f"{item['value']:g}", item["unit"]])
    return out.getvalue()
