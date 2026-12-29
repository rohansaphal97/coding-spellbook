import unittest
from datetime import date

from pantry import importer

CSV = """sku,name,amount,unit,expires
RICE,Rice,2,kg,2025-04-01
BEANS,Beans,3,box12,2025-06-30
"""


class ImporterTest(unittest.TestCase):
    def test_parses_a_delivery(self):
        lots = importer.parse_delivery(CSV, "annex")
        self.assertEqual([(l.sku, l.qty, l.unit, l.location) for l in lots],
                         [("RICE", 2000, "g", "annex"), ("BEANS", 36, "pc", "annex")])
        self.assertEqual(lots[0].expires, date(2025, 4, 1))

    def test_bad_unit_rejects_file(self):
        with self.assertRaises(importer.BadRow):
            importer.parse_delivery(CSV + "OIL,Oil,1,barrel,2025-01-01\n")

    def test_zero_amount_rejected(self):
        with self.assertRaises(importer.BadRow):
            importer.parse_delivery("sku,name,amount,unit,expires\nOIL,Oil,0,pc,2025-01-01\n")


if __name__ == "__main__":
    unittest.main()
