import os
import unittest
from datetime import date, timedelta

from hivelog import backup, config
from tests.helpers import DataDirTest


class BackupTest(DataDirTest):
    def test_backup_restore_and_prune(self):
        (config.DATA_DIR / "hives.json").write_text('{"schema_version": 1, "hives": {}}', encoding="utf-8")
        day = date(2026, 6, 1)
        path = backup.make_backup(day)
        self.assertTrue(os.path.exists(path))
        (config.DATA_DIR / "hives.json").write_text("broken", encoding="utf-8")
        backup.restore(os.path.basename(path))
        self.assertIn("schema_version", (config.DATA_DIR / "hives.json").read_text(encoding="utf-8"))
        self.assertEqual(backup.prune(day + timedelta(days=config.KEEP_BACKUP_DAYS + 1)),
                         ["hivelog-2026-06-01.zip"])


if __name__ == "__main__":
    unittest.main()
