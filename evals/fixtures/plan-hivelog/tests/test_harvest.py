import unittest

from hivelog import harvest
from tests.helpers import DataDirTest


class HarvestTest(DataDirTest):
    def test_totals_and_label(self):
        harvest.add_harvest("2026-07-04", "H01", 6.1, "2026-01")
        harvest.add_harvest("2026-07-04", "H02", 4.25, "2026-01")
        harvest.add_harvest("2025-08-29", "H01", 9.85, "2025-01")
        self.assertEqual(harvest.season_totals(2026), {"H01": 6.1, "H02": 4.25})
        self.assertEqual(harvest.batch_label("2026-01"), "Batch 2026-01 - hives H01, H02 - 10.3 kg extracted")

    def test_positive(self):
        with self.assertRaises(ValueError):
            harvest.add_harvest("2026-07-04", "H01", 0, "2026-01")


if __name__ == "__main__":
    unittest.main()
