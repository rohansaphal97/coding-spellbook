"""Queen records: data/queens.json, {hive_id: [queen, ...]} with the newest queen last.

    {"H01": [{"marked": "2025-06-07", "colour": "green", "source": "own swarm cell"}]}

The marking colour follows the international year code (last digit of the year).
"""

import json
import os

from hivelog import config

QUEENS_FILE = "queens.json"
COLOURS = {0: "blue", 1: "white", 2: "yellow", 3: "red", 4: "green",
           5: "blue", 6: "white", 7: "yellow", 8: "red", 9: "green"}


def _path():
    return config.data_path(QUEENS_FILE)


def load():
    if not os.path.exists(_path()):
        return {}
    with open(_path(), encoding="utf-8") as fh:
        return json.load(fh)


def save(queens):
    tmp = f"{_path()}.tmp"
    with open(tmp, "w", encoding="utf-8") as fh:
        json.dump(queens, fh, indent=1, sort_keys=True)
    os.replace(tmp, _path())


def colour_for(year):
    return COLOURS[year % 10]


def record_queen(hive_id, marked, source):
    queens = load()
    entry = {"marked": marked, "colour": colour_for(int(marked[:4])), "source": source}
    queens.setdefault(hive_id, []).append(entry)
    save(queens)
    return entry


def current_queen(hive_id):
    history = load().get(hive_id, [])
    return history[-1] if history else None


def queen_age_years(hive_id, year):
    q = current_queen(hive_id)
    return None if q is None else year - int(q["marked"][:4])
