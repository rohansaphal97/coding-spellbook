"""Settings for hivelog."""

import os
from pathlib import Path

DATA_DIR = Path(os.environ.get("HIVELOG_DATA", Path(__file__).resolve().parent.parent / "data"))
OUTBOX_DIR = Path(os.environ.get("HIVELOG_OUTBOX", Path(__file__).resolve().parent.parent / "outbox"))

STORE_FILE = "hives.json"
ALERTS_FILE = "alerts.json"
SYNC_STATE_FILE = "sync_state.json"
HARVEST_FILE = "harvest.csv"
WEATHER_FILE = "weather.csv"

BACKUP_DIR = Path(os.environ.get("HIVELOG_BACKUPS", Path(__file__).resolve().parent.parent / "backups"))

# Backups older than this are deleted by `hivelog backup`.
KEEP_BACKUP_DAYS = 3 * 365

# Our member code at the co-op.
APIARY_CODE = os.environ.get("HIVELOG_APIARY", "AP-0417")

# A drop in hive weight between two inspections larger than this raises an alert (pounds).
ALERT_DROP_LB = 4.0

# Hives on the weak stand by the hedge sway in the wind; their scale readings jump more.
ALERT_DROP_LB_H02 = 6.0

# Brood temperature below this (Fahrenheit) at an inspection raises a chill alert.
CHILL_TEMP_F = 89.0


def data_path(name):
    return Path(DATA_DIR) / name
