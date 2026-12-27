import unittest
from datetime import date

from ledgerlite import report, tax
from ledgerlite.catalog import Catalog
from ledgerlite.fx import RateTable
from ledgerlite.invoice import Customer, Invoice
from ledgerlite.money import Money

from helpers import PRICES, invoice, utc

RATES = """day,currency,rate
2024-03-07,EUR,1.0900
2024-03-08,EUR,1.0950
2024-03-11,EUR,1.0920
"""


class HiddenTierPriceTest(unittest.TestCase):
    def test_retail_then_wholesale(self):
        cat = Catalog.from_csv(PRICES)
        self.assertEqual(cat.price_for("SEAT", "retail").cents, 800)
        self.assertEqual(cat.price_for("SEAT", "wholesale").cents, 600)

    def test_wholesale_then_retail(self):
        cat = Catalog.from_csv(PRICES)
        self.assertEqual(cat.price_for("SEAT", "wholesale").cents, 600)
        self.assertEqual(cat.price_for("SEAT").cents, 800)

    def test_derived_member_price_after_retail(self):
        cat = Catalog.from_csv(PRICES)
        self.assertEqual(cat.price_for("PLAN-PRO").cents, 5000)
        self.assertEqual(cat.price_for("PLAN-PRO", "member").cents, 4500)
        self.assertEqual(cat.price_for("PLAN-PRO", "wholesale").cents, 4000)

    def test_batch_of_invoices_on_one_catalog(self):
        cat = Catalog.from_csv(PRICES)
        totals = []
        for number, tier in [("R-1", "retail"), ("R-2", "retail"), ("W-118", "wholesale"), ("M-7", "member")]:
            inv = invoice(number, tier=tier, region="west")
            inv.add_item(cat, "SEAT", 10)
            totals.append(inv.total().cents)
        self.assertEqual(totals, [8000, 8000, 6000, 7200])

    def test_update_price_seen_by_every_tier(self):
        cat = Catalog.from_csv(PRICES)
        for tier in ("retail", "member", "wholesale"):
            cat.price_for("PLAN-BASIC", tier)
        cat.update_price("PLAN-BASIC", "retail", Money(3000))
        self.assertEqual([cat.price_for("PLAN-BASIC", t).cents for t in ("retail", "member", "wholesale")],
                         [3000, 2700, 2400])

    def test_update_explicit_tier_price(self):
        cat = Catalog.from_csv(PRICES)
        cat.price_for("SEAT", "retail")
        cat.price_for("SEAT", "wholesale")
        cat.update_price("SEAT", "wholesale", Money(550))
        self.assertEqual(cat.price_for("SEAT", "wholesale").cents, 550)
        self.assertEqual(cat.price_for("SEAT", "retail").cents, 800)

    def test_lookups_stay_cached(self):
        cat = Catalog.from_csv(PRICES)
        self.assertIs(cat.price_for("PLAN-PRO", "member"), cat.price_for("PLAN-PRO", "member"))


class HiddenRateTableTest(unittest.TestCase):
    def test_two_days_on_one_table(self):
        table = RateTable.from_csv(RATES)
        self.assertEqual(str(table.rate_on("EUR", date(2024, 3, 7))), "1.0900")
        self.assertEqual(str(table.rate_on("EUR", date(2024, 3, 8))), "1.0950")

    def test_weekend_after_other_days(self):
        table = RateTable.from_csv(RATES)
        table.rate_on("EUR", date(2024, 3, 11))
        self.assertEqual(str(table.rate_on("EUR", date(2024, 3, 9))), "1.0950")
        self.assertEqual(str(table.rate_on("EUR", date(2024, 3, 7))), "1.0900")

    def test_converted_report_uses_each_invoice_day(self):
        cat = Catalog("EUR")
        cat.set_price("SEAT", "retail", Money(1000, "EUR"))
        cust = Customer("C-E", "Euro GmbH", region="west")
        invs = []
        for n, day in [("E-1", 7), ("E-2", 8), ("E-3", 11)]:
            inv = Invoice(n, cust, utc(2024, 3, day, 15, 0), currency="EUR")
            inv.add_item(cat, "SEAT", 10)
            invs.append(inv)
        totals = report.monthly_totals_converted(invs, RateTable.from_csv(RATES))
        self.assertEqual(totals["2024-03"], Money(10900 + 10950 + 10920, "USD"))

    def test_convert_on_two_days(self):
        table = RateTable.from_csv(RATES)
        self.assertEqual(table.convert(Money(10000, "EUR"), date(2024, 3, 7)), Money(10900, "USD"))
        self.assertEqual(table.convert(Money(10000, "EUR"), date(2024, 3, 11)), Money(10920, "USD"))

    def test_converted_report_over_two_months(self):
        table = RateTable.from_csv(RATES + "2024-04-02,EUR,1.0800\n")
        cat = Catalog("EUR")
        cat.set_price("SEAT", "retail", Money(1000, "EUR"))
        cust = Customer("C-E", "Euro GmbH", region="west")
        invs = []
        for n, issued in [("E-1", utc(2024, 3, 8, 15, 0)), ("E-2", utc(2024, 4, 3, 15, 0))]:
            inv = Invoice(n, cust, issued, currency="EUR")
            inv.add_item(cat, "SEAT", 10)
            invs.append(inv)
        totals = report.monthly_totals_converted(invs, table)
        self.assertEqual(dict(totals), {"2024-03": Money(10950, "USD"), "2024-04": Money(10800, "USD")})

    def test_correction_after_cached_lookup(self):
        table = RateTable.from_csv(RATES)
        table.rate_on("EUR", date(2024, 3, 7))
        table.rate_on("EUR", date(2024, 3, 8))
        table.add("EUR", date(2024, 3, 8), "1.2000")
        self.assertEqual(str(table.rate_on("EUR", date(2024, 3, 8))), "1.2000")


class HiddenTaxRateChangeTest(unittest.TestCase):
    def setUp(self):
        self._old = tax.RATES["north"]

    def tearDown(self):
        tax.set_rate("north", self._old)

    def test_rate_change_seen_with_capital_region(self):
        self.assertEqual(str(tax.rate_for("North")), "0.0825")
        tax.set_rate("north", "0.0850")
        self.assertEqual(str(tax.rate_for("North")), "0.0850")

    def test_rate_change_seen_by_every_spelling(self):
        for spelling in ("north", " NORTH ", "North"):
            tax.rate_for(spelling)
        tax.set_rate("North", "0.0850")
        self.assertEqual({str(tax.rate_for(s)) for s in ("north", " NORTH ", "North")}, {"0.0850"})

    def test_invoice_tax_after_change(self):
        cat = Catalog.from_csv(PRICES)
        before = invoice("N-1", region="North")
        before.add_item(cat, "PLAN-PRO", 2)
        self.assertEqual(before.tax().cents, 825)
        tax.set_rate("north", "0.0850")
        after = invoice("N-2", region="North")
        after.add_item(cat, "PLAN-PRO", 2)
        self.assertEqual(after.tax().cents, 850)


if __name__ == "__main__":
    unittest.main()
