import unittest
from datetime import date
from decimal import Decimal

from shipkit.labels import WIDTH, render_label
from shipkit.models import Address


class LabelTest(unittest.TestCase):
    def test_label_box(self):
        a = Address("Ann Example", "1 Main St", "Springfield", "12345", "US")
        text = render_label("ORD-7", a, Decimal("1.5"), "express", date(2024, 3, 8))
        lines = text.splitlines()
        self.assertTrue(all(len(line) == WIDTH for line in lines))
        self.assertIn("EXPRESS", lines[1])
        self.assertIn("ORD-7", lines[1])
        self.assertTrue(any("Springfield 12345" in line for line in lines))
        self.assertTrue(any("Weight: 1.5 kg" in line for line in lines))


if __name__ == "__main__":
    unittest.main()
