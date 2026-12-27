"""The inspection store: data/hives.json.

    {"schema_version": 1,
     "hives": {"H07": {"name": "...", "inspections": [{...}, ...]}, ...}}

The store is loaded once per process and kept in _CACHE. Call save() after a change.
"""

import json
import os
from dataclasses import asdict

from hivelog import config
from hivelog.model import Hive, Inspection

SCHEMA_VERSION = 1

_CACHE = None


class StoreError(Exception):
    pass


def _path():
    return config.data_path(config.STORE_FILE)


def _decode(raw):
    if raw.get("schema_version") != SCHEMA_VERSION:
        raise StoreError(f"unsupported schema_version {raw.get('schema_version')!r}")
    hives = {}
    for hive_id, h in raw["hives"].items():
        hives[hive_id] = Hive(hive_id, h["name"], [Inspection(**i) for i in h["inspections"]])
    return hives


def _encode(hives):
    return {
        "schema_version": SCHEMA_VERSION,
        "hives": {
            hid: {"name": h.name, "inspections": [asdict(i) for i in h.inspections]}
            for hid, h in sorted(hives.items())
        },
    }


def load():
    global _CACHE
    if _CACHE is None:
        path = _path()
        if os.path.exists(path):
            with open(path, encoding="utf-8") as fh:
                _CACHE = _decode(json.load(fh))
        else:
            _CACHE = {}
    return _CACHE


def save():
    hives = load()
    path = _path()
    tmp = f"{path}.tmp"
    with open(tmp, "w", encoding="utf-8") as fh:
        json.dump(_encode(hives), fh, indent=1)
    os.replace(tmp, path)


def reset_cache():
    """Forget the loaded store (tests, and the CLI after an import)."""
    global _CACHE
    _CACHE = None


def get_hive(hive_id):
    try:
        return load()[hive_id]
    except KeyError:
        raise StoreError(f"no hive {hive_id}") from None


def add_hive(hive_id, name):
    hives = load()
    if hive_id in hives:
        raise StoreError(f"hive {hive_id} exists")
    hives[hive_id] = Hive(hive_id, name)
    return hives[hive_id]


def add_inspection(hive_id, inspection):
    hive = get_hive(hive_id)
    if any(i.date == inspection.date for i in hive.inspections):
        raise StoreError(f"hive {hive_id} already has an inspection on {inspection.date}")
    hive.inspections.append(inspection)
    return inspection
