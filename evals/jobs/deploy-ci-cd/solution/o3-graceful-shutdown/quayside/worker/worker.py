"""The spool worker.

The harbour sensor gateway drops one JSON file per import job into <spool>/pending/:

    {"id": "job-0001", "records": [{"berth": "B4", "t": "2026-05-01T06:00:00Z", "occupied": true}, ...]}

The worker claims the oldest file by moving it to <spool>/processing/, stores every record (an upsert,
so a record that is stored twice does no harm), and moves the file to <spool>/done/.

Stopping (docs/runbook.rst, "Stopping and draining"): the first SIGTERM/SIGINT stops claiming jobs and
lets the current job finish; after QUAYSIDE_DRAIN_SECONDS, or on a second signal, the current job goes
back to pending/ between two records. The worker then exits 0.
"""

from __future__ import annotations

import json
import logging
import os
import signal
import threading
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
        self.stopping = threading.Event()
        self.stop_now = threading.Event()
        self.deadline: float | None = None

    def setup(self) -> None:
        for d in (self.pending, self.processing, self.done):
            d.mkdir(parents=True, exist_ok=True)
        db.init_db(self.settings.db_path)
        for path in sorted(self.processing.glob("*.json")):
            log.warning("job file %s was left by a stopped worker; back to pending", path.name)
            os.rename(path, self.pending / path.name)

    def on_signal(self, signum, frame) -> None:
        if self.stopping.is_set():
            log.info("second signal: stopping now")
            self.stop_now.set()
            return
        log.info("signal %s: finishing the current job, then stopping", signum)
        self.deadline = time.monotonic() + self.settings.drain_seconds
        self.stopping.set()

    def install_signal_handlers(self) -> None:
        signal.signal(signal.SIGTERM, self.on_signal)
        signal.signal(signal.SIGINT, self.on_signal)

    def must_abort(self) -> bool:
        return self.stop_now.is_set() or (self.deadline is not None and time.monotonic() >= self.deadline)

    def claim(self) -> Path | None:
        for path in sorted(self.pending.glob("*.json")):
            target = self.processing / path.name
            try:
                os.rename(path, target)
            except FileNotFoundError:
                continue  # another process took it
            return target
        return None

    def process(self, path: Path) -> bool:
        """Store the job. Returns False when it was put back in pending/ because of a stop."""
        job = json.loads(path.read_text(encoding="utf-8"))
        log.info("job %s: %d records", job.get("id"), len(job["records"]))
        with db.connect(self.settings.db_path) as conn:
            for rec in job["records"]:
                if self.must_abort():
                    os.rename(path, self.pending / path.name)
                    log.warning("job %s: not finished in the drain time; back to pending", job.get("id"))
                    return False
                db.upsert(conn, rec["berth"], rec["t"], rec["occupied"])
                conn.commit()
                if self.settings.record_delay:
                    self.stop_now.wait(self.settings.record_delay)  # QUAYSIDE_RECORD_DELAY, for load tests
        os.rename(path, self.done / path.name)
        log.info("job %s done", job.get("id"))
        return True

    def run(self, once: bool = False) -> int:
        self.setup()
        while not self.stopping.is_set():
            path = self.claim()
            if path is None:
                if once:
                    return 0
                self.stopping.wait(self.settings.poll_seconds)
                continue
            self.process(path)
        log.info("stopped")
        return 0
