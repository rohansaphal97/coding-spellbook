import unittest

from hivelog import queens
from tests.helpers import DataDirTest


class QueensTest(DataDirTest):
    def test_record_and_current(self):
        self.assertIsNone(queens.current_queen("H01"))
        queens.record_queen("H01", "2023-06-10", "bought")
        e = queens.record_queen("H01", "2025-06-14", "own swarm cell")
        self.assertEqual(e["colour"], "blue")
        self.assertEqual(queens.current_queen("H01")["marked"], "2025-06-14")
        self.assertEqual(queens.queen_age_years("H01", 2026), 1)


if __name__ == "__main__":
    unittest.main()
