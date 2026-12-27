"""Test helpers: a temporary data folder for each test."""

import shutil
import tempfile
import unittest
from pathlib import Path

from toolshed import config

MEMBERS = """\
M001|Ada Example|ada@example.com|plus
M002|Bo Sample|bo@example.com|basic
M003|Cy Placeholder|cy@example.com
"""


class DataDirTest(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self._old = config.DATA_DIR
        config.DATA_DIR = self.tmp
        (self.tmp / config.MEMBERS_FILE).write_text(MEMBERS, encoding="utf-8")

    def tearDown(self):
        config.DATA_DIR = self._old
        shutil.rmtree(self.tmp)
