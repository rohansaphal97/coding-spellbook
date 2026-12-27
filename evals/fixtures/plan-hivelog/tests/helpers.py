"""Test helpers: a temporary data folder and outbox for each test, and a fresh store cache."""

import shutil
import tempfile
import unittest
from pathlib import Path

from hivelog import config, store
from hivelog.model import Inspection


def insp(date, weight_lb=50.0, temp_f=93.0, queen=True, frames=5, inspector="Tester", notes="", treatment=""):
    return Inspection(date, inspector, weight_lb, temp_f, queen, frames, notes, treatment)


class DataDirTest(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self._old = (config.DATA_DIR, config.OUTBOX_DIR, config.BACKUP_DIR)
        config.DATA_DIR = self.tmp / "data"
        config.OUTBOX_DIR = self.tmp / "outbox"
        config.BACKUP_DIR = self.tmp / "backups"
        config.DATA_DIR.mkdir()
        store.reset_cache()

    def tearDown(self):
        config.DATA_DIR, config.OUTBOX_DIR, config.BACKUP_DIR = self._old
        store.reset_cache()
        shutil.rmtree(self.tmp)
