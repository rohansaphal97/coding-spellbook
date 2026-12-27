"""Alerts after an inspection: sudden weight drop (swarm or robbing) and chilled brood.

Alerts already raised are kept in data/alerts.json ({hive_id: [dates]}) so that the same
inspection does not raise the same alert twice.
"""

import json
import os

from hivelog import config, store


def _load_seen():
    path = config.data_path(config.ALERTS_FILE)
    if not os.path.exists(path):
        return {}
    with open(path, encoding="utf-8") as fh:
        return json.load(fh)


def _save_seen(seen):
    with open(config.data_path(config.ALERTS_FILE), "w", encoding="utf-8") as fh:
        json.dump(seen, fh, indent=1, sort_keys=True)


def check_hive(hive):
    """Alert messages for the latest inspection of one hive (not yet filtered by alerts.json)."""
    msgs = []
    last_two = hive.latest(2)
    if not last_two:
        return msgs
    latest = last_two[-1]
    if len(last_two) == 2:
        drop = last_two[0].weight_lb - latest.weight_lb
        if drop > getattr(config, f"ALERT_DROP_LB_{hive.hive_id}", config.ALERT_DROP_LB):
            msgs.append(f"{hive.hive_id} {latest.date}: weight dropped {drop:.1f} lb")
    if latest.temp_f < config.CHILL_TEMP_F:
        msgs.append(f"{hive.hive_id} {latest.date}: brood temperature {latest.temp_f:.1f} F")
    return msgs


def new_alerts():
    """Alerts for all hives that were not raised before. Records them in alerts.json."""
    seen = _load_seen()
    out = []
    for hive_id, hive in sorted(store.load().items()):
        latest = hive.latest(1)
        if not latest:
            continue
        date = latest[0].date
        if date in seen.get(hive_id, []):
            continue
        msgs = check_hive(hive)
        if msgs:
            out.extend(msgs)
            seen.setdefault(hive_id, []).append(date)
    _save_seen(seen)
    return out
