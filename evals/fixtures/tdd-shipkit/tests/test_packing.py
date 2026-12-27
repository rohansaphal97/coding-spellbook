import unittest
from decimal import Decimal

from shipkit.models import Box, Item
from shipkit.packing import STANDARD_BOXES, cheapest_box, fits_as_given, gross_weight, total_weight

D = Decimal


class PackingTest(unittest.TestCase):
    def test_fits_as_given(self):
        box = Box("S", D(25), D(18), D(10), D("0.15"), D(5), D("0.40"))
        self.assertTrue(fits_as_given(Item("A", D(25), D(18), D(10), D(1)), box))
        self.assertFalse(fits_as_given(Item("B", D(10), D(18), D(25), D(1)), box))

    def test_weights(self):
        items = [Item("A", D(1), D(1), D(1), D("0.5")), Item("B", D(1), D(1), D(1), D("1.25"))]
        self.assertEqual(total_weight(items), D("1.75"))
        self.assertEqual(gross_weight(items[0], STANDARD_BOXES[0]), D("0.65"))

    def test_cheapest_box_skips_inactive(self):
        boxes = [Box("X", D(1), D(1), D(1), D(0), D(1), D("0.10"), active=False), *STANDARD_BOXES]
        self.assertEqual(cheapest_box(boxes).name, "S")
        self.assertIsNone(cheapest_box([]))


if __name__ == "__main__":
    unittest.main()
