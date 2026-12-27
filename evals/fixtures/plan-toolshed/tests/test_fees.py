import unittest

from toolshed import config, fees
from tests.helpers import DataDirTest


class FeesTest(DataDirTest):
    def test_grace_days(self):
        self.assertEqual(fees.late_fee(config.GRACE_DAYS, "basic"), 0)
        self.assertEqual(fees.late_fee(config.GRACE_DAYS + 1, "basic"), 50)

    def test_plus_pays_less(self):
        self.assertEqual(fees.late_fee(config.GRACE_DAYS + 4, "plus"), 100)

    def test_cap(self):
        self.assertEqual(fees.late_fee(1000, "basic"), config.MAX_FEE_CENTS)

    def test_table_from_file(self):
        (self.tmp / "fees.ini").write_text("[per_day_cents]\nbasic = 70\n", encoding="utf-8")
        self.assertEqual(fees.late_fee(config.GRACE_DAYS + 1, "basic"), 70)
        self.assertEqual(fees.late_fee(config.GRACE_DAYS + 1, "plus"), 25)


if __name__ == "__main__":
    unittest.main()
