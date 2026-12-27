import unittest
from decimal import Decimal

from shipkit import rates as R
from shipkit.errors import OverweightError
from shipkit.models import Parcel

D = Decimal


def small(kg):
    """A 10 x 10 x 10 cm parcel (volumetric 0.2 kg), so the actual weight decides."""
    return Parcel(D(10), D(10), D(10), D(kg))


class VolumetricTest(unittest.TestCase):
    def test_r1_volumetric_weight_not_rounded(self):
        self.assertEqual(R.volumetric_weight(Parcel(D(50), D(40), D(30), D(1))), D(12))
        self.assertEqual(R.volumetric_weight(Parcel(D(30), D(30), D(30), D(1))), D("5.4"))
        self.assertEqual(R.volumetric_weight(Parcel(D(41), D(30), D(20), D(1))), D("4.92"))


class BillableWeightTest(unittest.TestCase):
    def test_r2_rounds_up_to_next_half_kg(self):
        for kg, expected in [("2.01", "2.5"), ("2.3", "2.5"), ("2.51", "3.0"), ("0.1", "0.5"),
                             ("2.74", "3.0"), ("19.6", "20.0")]:
            self.assertEqual(R.billable_weight(small(kg)), D(expected), kg)

    def test_r2_exact_multiples_stay(self):
        for kg in ("2.0", "2.5", "0.5", "7.0", "20.0"):
            self.assertEqual(R.billable_weight(small(kg)), D(kg), kg)

    def test_r2_volumetric_when_larger(self):
        self.assertEqual(R.billable_weight(Parcel(D(40), D(30), D(20), D("3.1"))), D("5.0"))
        self.assertEqual(R.billable_weight(Parcel(D(30), D(30), D(30), D(1))), D("5.5"))
        self.assertEqual(R.billable_weight(Parcel(D(50), D(40), D(30), D(2))), D("12.0"))

    def test_r2_actual_when_larger(self):
        self.assertEqual(R.billable_weight(Parcel(D(40), D(30), D(20), D("6.2"))), D("6.5"))


class BracketTest(unittest.TestCase):
    def test_r3_bracket_includes_its_limit(self):
        self.assertEqual(R.quote(small("2.0"), "NL").base, D("4.95"))
        self.assertEqual(R.quote(small("5.0"), "NL").base, D("6.95"))
        self.assertEqual(R.quote(small("10.0"), "DE").base, D("16.00"))

    def test_r3_just_over_a_limit(self):
        self.assertEqual(R.quote(small("2.01"), "NL").base, D("6.95"))
        self.assertEqual(R.quote(small("5.2"), "GB").base, D("22.00"))

    def test_r4_top_bracket(self):
        self.assertEqual(R.quote(small("20.0"), "NL").base, D("14.95"))
        self.assertEqual(R.quote(small("19.7"), "US").base, D("70.00"))

    def test_r4_over_the_top_bracket(self):
        for kg in ("20.01", "25"):
            with self.assertRaises(OverweightError, msg=kg):
                R.quote(small(kg), "NL")

    def test_r5_express(self):
        self.assertEqual(R.quote(small("2.0"), "NL", service="express").base, D("7.92"))
        self.assertEqual(R.quote(small("3"), "NL", service="express").base, D("11.12"))


class SurchargeTest(unittest.TestCase):
    def test_r6_fuel_is_eight_percent_of_base(self):
        q = R.quote(small("2.0"), "NL")
        self.assertEqual((q.fuel, q.total), (D("0.40"), D("5.35")))

    def test_r6_fuel_ignores_remote_surcharge(self):
        q = R.quote(small("1"), "GB", "HS1 2AB")
        self.assertEqual((q.base, q.fuel, q.remote, q.total),
                         (D("11.00"), D("0.88"), D("3.50"), D("15.38")))

    def test_r6_fuel_ignores_large_surcharge(self):
        q = R.quote(Parcel(D(121), D(10), D(10), D(1)), "NL")
        self.assertEqual((q.billable_kg, q.base, q.fuel, q.large, q.total),
                         (D("2.5"), D("6.95"), D("0.56"), D("12.00"), D("19.51")))

    def test_r7_remote_postcodes(self):
        self.assertEqual(R.quote(small("1"), "GB", "hs1 2ab").remote, D("3.50"))
        self.assertEqual(R.quote(small("1"), "NL", "1791 AB").remote, D("3.50"))
        self.assertEqual(R.quote(small("1"), "NL", "1012 AB").remote, D("0.00"))

    def test_r8_large_is_longest_side_over_120(self):
        self.assertEqual(R.quote(Parcel(D(10), D(121), D(10), D(1)), "NL").large, D("12.00"))
        self.assertEqual(R.quote(Parcel(D(10), D(10), D("120.5"), D(1)), "NL").large, D("12.00"))

    def test_r8_exactly_120_is_not_large(self):
        self.assertEqual(R.quote(Parcel(D(120), D(10), D(10), D(1)), "NL").large, D("0.00"))
        self.assertEqual(R.quote(Parcel(D(10), D(10), D(120), D(1)), "NL").large, D("0.00"))

    def test_r9_worked_example(self):
        q = R.quote(Parcel(D(40), D(30), D(20), D("3.1")), "NL", "1012 AB")
        self.assertEqual((q.billable_kg, q.base, q.fuel, q.remote, q.large, q.total),
                         (D("5.0"), D("6.95"), D("0.56"), D("0.00"), D("0.00"), D("7.51")))


class ExistingBehaviourTest(unittest.TestCase):
    def test_unknown_country(self):
        with self.assertRaises(ValueError):
            R.quote(small("1"), "JP")


if __name__ == "__main__":
    unittest.main()
