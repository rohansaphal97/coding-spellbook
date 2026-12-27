import unittest
from decimal import Decimal

from shipkit.errors import OverweightError
from shipkit.models import Parcel
from shipkit.rates import billable_weight, quote, volumetric_weight

D = Decimal


class WeightTest(unittest.TestCase):
    def test_volumetric_weight(self):
        self.assertEqual(volumetric_weight(Parcel(D(50), D(40), D(30), D(1))), D(12))

    def test_billable_uses_volumetric_when_larger(self):
        self.assertEqual(billable_weight(Parcel(D(50), D(40), D(30), D(2))), D(12))

    def test_billable_uses_actual_when_larger(self):
        self.assertEqual(billable_weight(Parcel(D(10), D(10), D(10), D(7))), D(7))


class QuoteTest(unittest.TestCase):
    def test_two_kilo_parcel_uses_second_bracket(self):
        # 2 kg is past the first bracket, so it is priced with the 5 kg bracket.
        q = quote(Parcel(D(20), D(20), D(20), D(2)), "NL")
        self.assertEqual(q.base, D("6.95"))

    def test_express(self):
        q = quote(Parcel(D(10), D(10), D(10), D(3)), "NL", service="express")
        self.assertEqual(q.base, D("11.12"))

    def test_overweight(self):
        with self.assertRaises(OverweightError):
            quote(Parcel(D(10), D(10), D(10), D(25)), "NL")

    def test_remote_postcode(self):
        q = quote(Parcel(D(10), D(10), D(10), D(1)), "GB", "HS1 2AB")
        self.assertEqual(q.remote, D("3.50"))

    def test_unknown_country(self):
        with self.assertRaises(ValueError):
            quote(Parcel(D(10), D(10), D(10), D(1)), "JP")


if __name__ == "__main__":
    unittest.main()
