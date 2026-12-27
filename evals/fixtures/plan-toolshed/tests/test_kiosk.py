import tempfile
import unittest
from pathlib import Path

from kiosk import kiosk_app


class KioskTest(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.log = self.tmp / "kiosk_loans.csv"
        self.members = {"M001": "plus", "M002": "basic"}

    def test_visit_writes_rows_and_receipt(self):
        text = kiosk_app.visit("M001", "02/03/2026", ["T1", "T2"], self.members, set(), self.log)
        self.assertIn("Due back: 16/03/2026", text)
        rows = self.log.read_text(encoding="utf-8").splitlines()
        self.assertEqual(rows, ["member_id,tool_id,date", "M001,T1,02/03/2026", "M001,T2,02/03/2026"])

    def test_unknown_and_blocked(self):
        with self.assertRaises(kiosk_app.KioskError):
            kiosk_app.visit("M999", "02/03/2026", ["T1"], self.members, set(), self.log)
        with self.assertRaises(kiosk_app.KioskError):
            kiosk_app.visit("M002", "02/03/2026", ["T1"], self.members, {"M002"}, self.log)

    def test_too_many_tools(self):
        tools = [f"T{i}" for i in range(kiosk_app.MAX_TOOLS_PER_VISIT + 1)]
        with self.assertRaises(kiosk_app.KioskError):
            kiosk_app.visit("M001", "02/03/2026", tools, self.members, set(), self.log)

    def test_bad_date(self):
        with self.assertRaises(kiosk_app.KioskError):
            kiosk_app.visit("M001", "2026-03-02", ["T1"], self.members, set(), self.log)


if __name__ == "__main__":
    unittest.main()
