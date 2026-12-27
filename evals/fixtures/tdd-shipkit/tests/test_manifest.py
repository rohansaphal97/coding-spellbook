import unittest
from datetime import date
from decimal import Decimal

from shipkit.manifest import COLUMNS, manifest_name, to_csv


class ManifestTest(unittest.TestCase):
    def test_header_and_one_row(self):
        row = {"order_id": "A1", "name": "Ann Example", "line1": "1 Main St", "city": "Springfield",
               "postcode": "12345", "country": "US", "weight_kg": Decimal("1.500"),
               "service": "standard", "price": Decimal("19.00")}
        self.assertEqual(
            to_csv([row]),
            ",".join(COLUMNS) + "\n"
            "A1,Ann Example,1 Main St,Springfield,12345,US,1.500,standard,19.00",
        )

    def test_file_name(self):
        self.assertEqual(manifest_name(date(2024, 3, 8)), "AMS1-2024-03-08.csv")


if __name__ == "__main__":
    unittest.main()
