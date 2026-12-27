"""Weekly upload to the co-op (format coop-v1, see docs/coop_contract.rst).

The co-op server collects files from our outbox folder. For each hive with inspections newer
than the last upload, we write one file outbox/hive-<hive_id>-<latest date>.json. The date of
the last uploaded inspection per hive is kept in data/sync_state.json ({hive_id: date}).
"""

import json
import os
from dataclasses import asdict

from hivelog import config, store

FORMAT = "coop-v1"


def _load_state():
    path = config.data_path(config.SYNC_STATE_FILE)
    if not os.path.exists(path):
        return {}
    with open(path, encoding="utf-8") as fh:
        return json.load(fh)


def _save_state(state):
    with open(config.data_path(config.SYNC_STATE_FILE), "w", encoding="utf-8") as fh:
        json.dump(state, fh, indent=1, sort_keys=True)


LOCAL_FIELDS = ("treatment",)  # kept in the store, not sent to the co-op


def _record(hive_id, inspection):
    rec = asdict(inspection)
    for name in LOCAL_FIELDS:
        rec.pop(name, None)
    return dict(hive=hive_id, **rec)


def build_payload(hive_id, inspections):
    return {
        "format": FORMAT,
        "apiary": config.APIARY_CODE,
        "records": [_record(hive_id, i) for i in inspections],
    }


def pending():
    """{hive_id: [inspections not yet uploaded]}"""
    state = _load_state()
    out = {}
    for hive_id, hive in sorted(store.load().items()):
        last = state.get(hive_id, "")
        new = sorted((i for i in hive.inspections if i.date > last), key=lambda i: i.date)
        if new:
            out[hive_id] = new
    return out


def write_outbox():
    """Write the upload files. Returns the paths written."""
    os.makedirs(config.OUTBOX_DIR, exist_ok=True)
    state = _load_state()
    written = []
    for hive_id, new in pending().items():
        path = os.path.join(config.OUTBOX_DIR, f"hive-{hive_id}-{new[-1].date}.json")
        with open(path, "w", encoding="utf-8") as fh:
            json.dump(build_payload(hive_id, new), fh, indent=1)
        state[hive_id] = new[-1].date
        written.append(path)
    _save_state(state)
    return written
