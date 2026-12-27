import unittest
from decimal import Decimal

from shipkit.errors import InvalidParcel
from shipkit.models import Box, Item, Parcel

D = Decimal


class ModelsTest(unittest.TestCase):
    def test_parcel_needs_positive_values(self):
        with self.assertRaises(InvalidParcel):
            Parcel(D(0), D(10), D(10), D(1))
        with self.assertRaises(InvalidParcel):
            Parcel(D(10), D(10), D(10), D(-1))

    def test_parcel_refuses_float(self):
        with self.assertRaises(TypeError):
            Parcel(10.0, D(10), D(10), D(1))

    def test_item_sides(self):
        item = Item("MUG-1", D(12), D(9), D(10), D("0.4"))
        self.assertEqual(item.sides, (D(12), D(9), D(10)))

    def test_box_volume_and_defaults(self):
        box = Box("S", D(25), D(18), D(10), D("0.15"), D(5), D("0.40"))
        self.assertEqual(box.volume_cm3, D(4500))
        self.assertTrue(box.active)

    def test_box_cost_cannot_be_negative(self):
        with self.assertRaises(InvalidParcel):
            Box("S", D(25), D(18), D(10), D("0.15"), D(5), D("-1"))


if __name__ == "__main__":
    unittest.main()
