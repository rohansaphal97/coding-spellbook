import unittest

from ledgerlite.catalog import Catalog, UnknownSku
from ledgerlite.money import Money

from helpers import catalog


class CatalogTest(unittest.TestCase):
    def test_retail_price(self):
        self.assertEqual(catalog().price_for("PLAN-PRO").cents, 5000)

    def test_explicit_tier_price(self):
        self.assertEqual(catalog().price_for("SEAT", "wholesale").cents, 600)

    def test_tier_fallback_uses_multiplier(self):
        self.assertEqual(catalog().price_for("PLAN-PRO", "member").cents, 4500)

    def test_unknown_sku(self):
        with self.assertRaises(UnknownSku):
            catalog().price_for("NOPE")

    def test_unknown_tier(self):
        with self.assertRaises(ValueError):
            catalog().price_for("SEAT", "vip")

    def test_lookup_is_cached(self):
        cat = catalog()
        self.assertIs(cat.price_for("SEAT"), cat.price_for("SEAT"))

    def test_skus(self):
        cat = Catalog()
        cat.set_price("B", "retail", Money(1))
        cat.set_price("A", "retail", Money(1))
        self.assertEqual(cat.skus(), ["A", "B"])


if __name__ == "__main__":
    unittest.main()
