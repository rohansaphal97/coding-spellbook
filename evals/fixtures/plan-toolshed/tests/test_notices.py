import unittest
from datetime import date

from toolshed import notices, storage
from toolshed.members import Member


class NoticesTest(unittest.TestCase):
    def test_slip(self):
        loan = storage.Loan("L00001", "M001", "T1", date(2026, 3, 2), date(2026, 3, 16))
        text = notices.loan_slip(loan)
        self.assertIn("Due:     16/03/2026", text)
        self.assertIn("within 14 days", text)

    def test_letter(self):
        loan = storage.Loan("L00001", "M001", "T1", date(2026, 3, 2), date(2026, 3, 16))
        text = notices.overdue_letter(loan, Member("M001", "Ada", "ada@example.com", "plus"))
        self.assertIn("Dear Ada", text)
        self.assertIn("due back on 16/03/2026", text)


if __name__ == "__main__":
    unittest.main()
