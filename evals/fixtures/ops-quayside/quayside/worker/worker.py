"""The spool worker.

The harbour sensor gateway drops one JSON file per import job into <spool>/pending/:

    {"id": "job-0001", "records": [{"berth": "B4", "t": "2026-05-01T06:00:00Z", "occupied": true}, ...]}

The worker claims the oldest file by moving it to <spool>/processing/, stores every record (an upsert,
so a record that is stored twice does no harm), and moves the file to <spool>/done/.
"""

from __future__ import annotations

import json
import logging
import os
import time
from pathlib import Path

from quayside.core import db
from quayside.core.config import Settings

log = logging.getLogger("quayside.worker")


class Worker:
    def __init__(self, settings: Settings):
        self.settings = settings
        self.spool = Path(settings.spool_dir)
        self.pending = self.spool / "pending"
        self.processing = self.spool / "processing"
        self.done = self.spool / "done"

    def setup(self) -> None:
        for d in (self.pending, self.processing, self.done):
            d.mkdir(parents=True, exist_ok=True)
        db.init_db(self.settings.db_path)

    def claim(self) -> Path | None:
        for path in sorted(self.pending.glob("*.json")):
            target = self.processing / path.name
            try:
                os.rename(path, target)
            except FileNotFoundError:
                continue  # another process took it
            return target
        return None

    def process(self, path: Path) -> None:
        job = json.loads(path.read_text(encoding="utf-8"))
        log.info("job %s: %d records", job.get("id"), len(job["records"]))
        with db.connect(self.settings.db_path) as conn:
            for rec in job["records"]:
                db.upsert(conn, rec["berth"], rec["t"], rec["occupied"])
                conn.commit()
                if self.settings.record_delay:
                    time.sleep(self.settings.record_delay)  # QUAYSIDE_RECORD_DELAY, for load tests
        os.rename(path, self.done / path.name)
        log.info("job %s done", job.get("id"))

    def run(self, once: bool = False) -> int:
        self.setup()
        while True:
            path = self.claim()
            if path is None:
                if once:
                    return 0
                time.sleep(self.settings.poll_seconds)
                continue
            self.process(path)
