import unittest

from ledgerlite.money import CurrencyMismatch, Money, total


class MoneyTest(unittest.TestCase):
    def test_parse(self):
        self.assertEqual(Money.parse("19.99").cents, 1999)
        self.assertEqual(Money.parse("$1,250.5").cents, 125050)
        self.assertEqual(Money.parse("0.005").cents, 1)

    def test_parse_rejects_text(self):
        with self.assertRaises(ValueError):
            Money.parse("ten")

    def test_add_and_sub(self):
        self.assertEqual((Money(150) + Money(250)).cents, 400)
        self.assertEqual((Money(150) - Money(250)).cents, -100)

    def test_currency_mismatch(self):
        with self.assertRaises(CurrencyMismatch):
            Money(1, "USD") + Money(1, "EUR")

    def test_scale_rounds_half_up(self):
        self.assertEqual(Money(1000).scale("0.5").cents, 500)
        self.assertEqual(Money(5).scale("0.5").cents, 3)
        self.assertEqual(Money(1999).scale("0.1").cents, 200)

    def test_allocate_adds_up(self):
        parts = Money(10000).allocate(3)
        self.assertEqual([p.cents for p in parts], [3334, 3333, 3333])
        self.assertEqual(total(parts).cents, 10000)

    def test_format(self):
        self.assertEqual(Money(123456).format(), "1,234.56 USD")
        self.assertEqual(Money(-5).format(), "-0.05 USD")


if __name__ == "__main__":
    unittest.main()
