import unittest
from datetime import date

from ledgerlite.money import Money
from ledgerlite.periods import Period, period_containing, prorate

from helpers import catalog, invoice, utc


class PeriodTest(unittest.TestCase):
    def test_period_containing(self):
        p = period_containing(date(2024, 5, 20), 10)
        self.assertEqual((p.start, p.end), (date(2024, 5, 10), date(2024, 6, 10)))

    def test_period_before_anchor(self):
        p = period_containing(date(2024, 5, 3), 10)
        self.assertEqual((p.start, p.end), (date(2024, 4, 10), date(2024, 5, 10)))

    def test_anchor_clamped_to_month_end(self):
        p = period_containing(date(2024, 2, 15), 31)
        self.assertEqual((p.start, p.end), (date(2024, 1, 31), date(2024, 2, 29)))

    def test_prorate_half(self):
        p = Period(date(2024, 6, 1), date(2024, 7, 1))
        self.assertEqual(prorate(Money(3000), date(2024, 6, 16), p).cents, 1500)

    def test_prorate_outside_period(self):
        p = Period(date(2024, 6, 1), date(2024, 7, 1))
        with self.assertRaises(ValueError):
            prorate(Money(3000), date(2024, 7, 1), p)


class InvoiceTest(unittest.TestCase):
    def test_totals(self):
        inv = invoice()
        inv.add_item(catalog(), "PLAN-PRO", 2)
        inv.add_item(catalog(), "SEAT", 10)
        self.assertEqual(inv.subtotal().cents, 18000)
        self.assertEqual(inv.tax().cents, 1485)
        self.assertEqual(inv.total().cents, 19485)

    def test_plan_change(self):
        inv = invoice()
        p = Period(date(2024, 6, 1), date(2024, 7, 1))
        line = inv.add_plan_change("PLAN-PRO", Money(2000), Money(5000), date(2024, 6, 16), p)
        self.assertEqual(line.total.cents, 1500)

    def test_due_date(self):
        inv = invoice(issued=utc(2024, 5, 15, 12, 0))
        self.assertEqual(inv.issue_date(), date(2024, 5, 15))
        self.assertEqual(inv.due_date(), date(2024, 6, 14))

    def test_naive_timestamp_rejected(self):
        from datetime import datetime

        from ledgerlite.invoice import Customer, Invoice

        with self.assertRaises(ValueError):
            Invoice("X", Customer("c", "c"), datetime(2024, 1, 1))

    def test_installments(self):
        inv = invoice()
        inv.add_item(catalog(), "PLAN-BASIC", 5)
        self.assertEqual(sum(m.cents for m in inv.installments(3)), inv.total().cents)


if __name__ == "__main__":
    unittest.main()
