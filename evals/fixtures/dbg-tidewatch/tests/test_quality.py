import os
import tempfile
import unittest
from datetime import timedelta

from tidewatch import gaps, rollup
from tidewatch.alerts import Alert
from tidewatch.escalation import Escalator
from tidewatch.health import HealthBoard
from tidewatch.ingest import Ingestor
from tidewatch.store import ReadingStore

from helpers import reading, series, utc


class GapsTest(unittest.TestCase):
    def test_gap_in_one_series(self):
        rows = series("Gull Point", utc(2024, 7, 1, 0, 0), 6) + series("Gull Point", utc(2024, 7, 1, 1, 30), 3)
        found = gaps.find_gaps(rows)
        self.assertEqual([(g.station, g.missing, g.minutes) for g in found], [("gull point", 3, 40.0)])

    def test_small_delay_is_not_a_gap(self):
        rows = [reading(ts=utc(2024, 7, 1, 0, 0)), reading(ts=utc(2024, 7, 1, 0, 11, 30))]
        self.assertEqual(gaps.find_gaps(rows), [])

    def test_coverage(self):
        rows = series("Gull Point", utc(2024, 7, 1, 0, 0), 3)
        cov = gaps.coverage(rows, utc(2024, 7, 1, 0, 0), utc(2024, 7, 1, 1, 0))
        self.assertEqual(cov, {("gull point", "water_level"): 0.5})


class HealthTest(unittest.TestCase):
    def test_statuses(self):
        board = HealthBoard(["Gull Point", "Île Rouge"])
        board.observe(reading("Gull Point", ts=utc(2024, 7, 1, 10, 0)))
        self.assertEqual(board.statuses(utc(2024, 7, 1, 10, 20)), {"gull point": "ok", "île rouge": "unknown"})
        self.assertEqual(board.stale(utc(2024, 7, 1, 10, 45)), ["gull point"])
        self.assertEqual(board.station("gull point").silent_minutes(utc(2024, 7, 1, 10, 45)), 45)


class EscalationTest(unittest.TestCase):
    def _alarm(self, metric, ts, station="gull point"):
        return Alert(station, metric, "alarm", 99.0, 90.0, ts)

    def test_escalates_every_15_minutes(self):
        esc = Escalator("gull point")
        esc.notify(self._alarm("wind", utc(2024, 7, 1, 10, 0)))
        self.assertEqual(esc.level("wind", utc(2024, 7, 1, 10, 10)), "primary")
        self.assertEqual(esc.level("wind", utc(2024, 7, 1, 10, 20)), "secondary")
        self.assertEqual(esc.pending(utc(2024, 7, 1, 11, 0)), [("wind", "manager")])

    def test_warn_does_not_page(self):
        esc = Escalator("gull point")
        esc.notify(Alert("gull point", "temp", "warn", 36.0, 35.0, utc(2024, 7, 1, 10, 0)))
        self.assertEqual(esc.pending(utc(2024, 7, 1, 10, 30)), [])

    def test_ack_closes_page(self):
        esc = Escalator("gull point")
        esc.notify(self._alarm("water_level", utc(2024, 7, 1, 10, 0)))
        self.assertTrue(esc.ack("water_level"))
        self.assertIsNone(esc.level("water_level", utc(2024, 7, 1, 10, 30)))
        self.assertFalse(esc.ack("water_level"))


class RollupTest(unittest.TestCase):
    def test_daily(self):
        rows = series("Gull Point", utc(2024, 7, 1, 23, 0), 9, value=1.0)
        out = rollup.daily(rows)
        self.assertEqual([(r.day.day, r.count) for r in out], [(1, 6), (2, 3)])
        self.assertEqual(out[1].min, 1.06)
        self.assertIn("gull point", rollup.format_rollups(out))

    def test_by_key_rejects_doubles(self):
        rows = rollup.daily(series("Gull Point", utc(2024, 7, 1, 1, 0), 2))
        with self.assertRaises(ValueError):
            rollup.by_key(rows + rows)


class IngestTest(unittest.TestCase):
    def test_retry_is_dropped(self):
        ing = Ingestor(ReadingStore())
        body = {"station": "Gull Point", "ts": "2024-07-01T10:00:00Z", "value": "1.5", "unit": "m"}
        self.assertEqual(ing.post(body)["status"], "stored")
        self.assertEqual(ing.post(dict(body))["status"], "duplicate")
        self.assertEqual((ing.store.count(), ing.duplicates), (1, 1))

    def test_load_file_then_resend(self):
        ing = Ingestor(ReadingStore())
        text = "".join(f"Île Rouge,2024-07-02T10:{m:02d}:00Z,1.{m},m\n" for m in range(0, 60, 10))
        with tempfile.TemporaryDirectory() as tmp:
            path = os.path.join(tmp, "a.csv")
            with open(path, "w", encoding="utf-8") as fh:
                fh.write(text)
            self.assertEqual(ing.load_file(path), (6, []))
            self.assertEqual(ing.load_file(path), (0, []))
        self.assertEqual(ing.duplicates, 6)


if __name__ == "__main__":
    unittest.main()
