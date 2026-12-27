import unittest
from decimal import Decimal

from shipkit.units import format_kg, parse_length, parse_weight, require_decimal


class UnitsTest(unittest.TestCase):
    def test_parse_weight_units(self):
        self.assertEqual(parse_weight("1.2 kg"), Decimal("1.2"))
        self.assertEqual(parse_weight("500g"), Decimal("0.500"))
        self.assertEqual(parse_weight(" 2 LB "), Decimal("0.90718474"))

    def test_parse_length_units(self):
        self.assertEqual(parse_length("30 cm"), Decimal("30"))
        self.assertEqual(parse_length("300 mm"), Decimal("30.0"))
        self.assertEqual(parse_length("10 in"), Decimal("25.40"))

    def test_bad_quantities(self):
        for text in ("", "kg", "1.2", "1,2 kg", "3 stone", "-1 kg"):
            with self.subTest(text=text):
                with self.assertRaises(ValueError):
                    parse_weight(text)

    def test_require_decimal_refuses_float_and_bool(self):
        with self.assertRaises(TypeError):
            require_decimal(1.5, "x")
        with self.assertRaises(TypeError):
            require_decimal(True, "x")
        self.assertEqual(require_decimal(3, "x"), Decimal(3))

    def test_format_kg(self):
        self.assertEqual(format_kg(Decimal("1.50")), "1.5 kg")
        self.assertEqual(format_kg(Decimal("12")), "12 kg")


if __name__ == "__main__":
    unittest.main()
