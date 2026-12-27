import unittest

from ledgerlite.discounts import FixedOff, PercentOff
from ledgerlite.money import Money
from ledgerlite.tax import UnknownRegion, compute_tax, rate_for

from helpers import catalog, invoice


class TaxTest(unittest.TestCase):
    def test_rate(self):
        self.assertEqual(str(rate_for("North")), "0.0825")

    def test_compute_tax(self):
        self.assertEqual(compute_tax(Money(10000), "north").cents, 825)
        self.assertEqual(compute_tax(Money(10000), "west").cents, 0)

    def test_no_tax_on_credit(self):
        self.assertEqual(compute_tax(Money(-500), "north").cents, 0)

    def test_unknown_region(self):
        with self.assertRaises(UnknownRegion):
            rate_for("mars")


class DiscountTest(unittest.TestCase):
    def test_percent_off_matching_lines(self):
        inv = invoice()
        inv.add_item(catalog(), "PLAN-PRO")
        inv.add_item(catalog(), "SEAT", 5)
        inv.add_rule(PercentOff(10, sku_prefix="PLAN"))
        self.assertEqual([d.cents for d in inv.discounts()], [500, 0])

    def test_fixed_off_applies_once(self):
        inv = invoice()
        inv.add_item(catalog(), "SEAT", 2)
        inv.add_item(catalog(), "SEAT", 3)
        inv.add_rule(FixedOff(Money(500)))
        self.assertEqual([d.cents for d in inv.discounts()], [500, 0])

    def test_line_never_negative(self):
        inv = invoice()
        inv.add_item(catalog(), "SEAT")
        inv.add_rule(FixedOff(Money(5000)))
        self.assertEqual(inv.net().cents, 0)


if __name__ == "__main__":
    unittest.main()
