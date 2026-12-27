import unittest
from datetime import date

from ledgerlite import report
from ledgerlite.catalog import Catalog
from ledgerlite.fx import NoRate, RateTable
from ledgerlite.invoice import Customer, Invoice
from ledgerlite.money import Money
from ledgerlite.tax import rate_for, set_rate

from helpers import utc

RATES = """day,currency,rate
2024-03-07,EUR,1.0900
2024-03-08,EUR,1.0950
2024-03-11,EUR,1.0920
"""


class RateTableTest(unittest.TestCase):
    def test_published_day(self):
        self.assertEqual(str(RateTable.from_csv(RATES).rate_on("EUR", date(2024, 3, 8))), "1.0950")

    def test_reporting_currency_is_one(self):
        self.assertEqual(RateTable.from_csv(RATES).rate_on("USD", date(2024, 3, 9)), 1)

    def test_before_first_rate(self):
        with self.assertRaises(NoRate):
            RateTable.from_csv(RATES).rate_on("EUR", date(2024, 3, 1))

    def test_convert_rounds_half_up(self):
        table = RateTable.from_csv(RATES)
        self.assertEqual(table.convert(Money(1000, "EUR"), date(2024, 3, 7)), Money(1090, "USD"))

    def test_correction_replaces_rate(self):
        table = RateTable.from_csv(RATES)
        table.add("EUR", date(2024, 3, 11), "1.1000")
        self.assertEqual(str(table.rate_on("EUR", date(2024, 3, 11))), "1.1000")

    def test_monthly_totals_converted(self):
        cat = Catalog("EUR")
        cat.set_price("SEAT", "retail", Money(1000, "EUR"))
        inv = Invoice("E-1", Customer("C-E", "Euro GmbH", region="west"), utc(2024, 3, 7, 15, 0), currency="EUR")
        inv.add_item(cat, "SEAT", 2)
        totals = report.monthly_totals_converted([inv], RateTable.from_csv(RATES))
        self.assertEqual(totals["2024-03"], Money(2180, "USD"))


class TaxRateChangeTest(unittest.TestCase):
    def test_set_rate(self):
        old = str(rate_for("south"))
        try:
            set_rate("south", "0.0650")
            self.assertEqual(str(rate_for("south")), "0.0650")
        finally:
            set_rate("south", old)

    def test_set_rate_validates(self):
        with self.assertRaises(ValueError):
            set_rate("south", "6.5")


if __name__ == "__main__":
    unittest.main()
