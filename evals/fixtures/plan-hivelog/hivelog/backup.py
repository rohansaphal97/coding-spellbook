"""Backups of the data folder: `hivelog backup` (run each night, see deploy/crontab).

Each run writes backups/hivelog-YYYY-MM-DD.zip with every file of the data folder, then
deletes backups older than config.KEEP_BACKUP_DAYS.
"""

import os
import zipfile
from datetime import date, timedelta

from hivelog import config

PREFIX = "hivelog-"


def _name(day):
    return f"{PREFIX}{day.isoformat()}.zip"


def make_backup(day=None):
    day = day or date.today()
    os.makedirs(config.BACKUP_DIR, exist_ok=True)
    path = os.path.join(config.BACKUP_DIR, _name(day))
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as zf:
        for name in sorted(os.listdir(config.DATA_DIR)):
            full = os.path.join(config.DATA_DIR, name)
            if os.path.isfile(full):
                zf.write(full, arcname=name)
    return path


def prune(day=None):
    day = day or date.today()
    cutoff = day - timedelta(days=config.KEEP_BACKUP_DAYS)
    removed = []
    if not os.path.isdir(config.BACKUP_DIR):
        return removed
    for name in sorted(os.listdir(config.BACKUP_DIR)):
        if name.startswith(PREFIX) and name.endswith(".zip"):
            stamp = date.fromisoformat(name[len(PREFIX):-4])
            if stamp < cutoff:
                os.remove(os.path.join(config.BACKUP_DIR, name))
                removed.append(name)
    return removed


def restore(name):
    """Put the files of one backup back into the data folder."""
    path = os.path.join(config.BACKUP_DIR, name)
    with zipfile.ZipFile(path) as zf:
        zf.extractall(config.DATA_DIR)
    return path
