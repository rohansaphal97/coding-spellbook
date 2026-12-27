"""Ingest with duplicate detection.

In production every reading goes through one Ingestor: vendor B posts through post(), vendor A
logger files through load_file(). Vendor B retries a post when it gets no answer in time, and the
loggers re-send the last hour after a reconnect, so the same reading can arrive more than once,
sometimes with the station name spelled differently or the timestamp in another UTC offset.

A reading is a duplicate when it has the same station key (stations.canonical), the same instant
and the same metric as a reading already ingested. Duplicates are counted and dropped; the first
copy wins. See docs/quality.rst.
"""

from __future__ import annotations

from typing import Iterable, Optional

from . import parse
from .api import BadRequest, reading_to_dict
from .store import ReadingStore


class Ingestor:
    """`seen`: identities (see _identity) of readings already stored elsewhere, for example in the
    archive, so that re-sent copies of them are dropped too. The set is copied, not changed."""

    def __init__(self, store: ReadingStore, seen: Optional[set] = None):
        self.store = store
        self.duplicates = 0
        self._seen: set[tuple] = set(seen) if seen is not None else set()

    @staticmethod
    def _identity(reading: parse.Reading) -> tuple:
        return (reading.station, reading.ts, reading.metric)

    def _accept(self, reading: parse.Reading) -> bool:
        key = self._identity(reading)
        if key in self._seen:
            self.duplicates += 1
            return False
        self._seen.add(key)
        self.store.add(reading)
        return True

    def post(self, body: dict) -> dict:
        """POST /readings through the ingest path. Returns the stored reading, or a duplicate notice."""
        try:
            reading = parse.make_reading(body["station"], body["ts"], body["value"], body["unit"])
        except KeyError as exc:
            raise BadRequest(f"missing field {exc.args[0]}") from exc
        except parse.ParseError as exc:
            raise BadRequest(str(exc)) from exc
        if not self._accept(reading):
            return {"status": "duplicate"}
        return dict(reading_to_dict(reading), status="stored")

    def add_many(self, readings: Iterable[parse.Reading]) -> int:
        """Ingest parsed readings; returns how many were stored (not duplicates)."""
        return sum(1 for r in readings if self._accept(r))

    def load_file(self, path, strict: bool = False) -> tuple[int, list[str]]:
        """Ingest a vendor A logger file: (readings stored, errors of skipped lines)."""
        readings, errors = parse.load_file(path, strict=strict)
        return self.add_many(readings), errors
