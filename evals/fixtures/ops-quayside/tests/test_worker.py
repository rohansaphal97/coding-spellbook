import json
import os
import tempfile
import unittest
from pathlib import Path

from quayside.core import db
from quayside.core.config import load_settings
from quayside.worker.worker import Worker


class WorkerTest(unittest.TestCase):
    def test_once_processes_pending(self):
        with tempfile.TemporaryDirectory() as tmp:
            spool = Path(tmp) / "spool"
            (spool / "pending").mkdir(parents=True)
            job = {"id": "job-1", "records": [{"berth": "B2", "t": "2026-05-01T06:00:00Z", "occupied": False}]}
            (spool / "pending" / "job-1.json").write_text(json.dumps(job))
            s = load_settings("worker", {"QUAYSIDE_DB_PATH": os.path.join(tmp, "q.db"),
                                         "QUAYSIDE_SPOOL_DIR": str(spool), "QUAYSIDE_UPSTREAM_TOKEN": "t"})
            self.assertEqual(Worker(s).run(once=True), 0)
            self.assertTrue((spool / "done" / "job-1.json").exists())
            with db.connect(s.db_path) as conn:
                self.assertEqual(conn.execute("SELECT COUNT(*) FROM readings").fetchone()[0], 1)


if __name__ == "__main__":
    unittest.main()
