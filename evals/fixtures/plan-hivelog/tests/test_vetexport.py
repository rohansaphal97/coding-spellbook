import unittest

from hivelog import store, vetexport
from tests.helpers import DataDirTest, insp


class VetExportTest(DataDirTest):
    def test_rows(self):
        store.add_hive("H01", "North")
        store.add_inspection("H01", insp("2025-08-01", inspector="Ada", treatment="thymol strips"))
        store.add_inspection("H01", insp("2025-09-01", inspector="Bo"))
        store.add_inspection("H01", insp("2026-08-01", inspector="Cy", treatment="oxalic acid"))
        self.assertEqual(vetexport.medicine_rows(2025), [["H01", "2025-08-01", "thymol strips", "Ada"]])


if __name__ == "__main__":
    unittest.main()
