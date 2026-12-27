import unittest
from datetime import date, timedelta

from toolshed import config, loans, storage
from tests.helpers import DataDirTest

DAY = date(2026, 3, 2)


class LoansTest(DataDirTest):
    def test_checkout_sets_due_date(self):
        loan = loans.checkout("M001", "T1", today=DAY)
        self.assertEqual(loan.due_date, DAY + timedelta(days=config.LOAN_DAYS))
        self.assertEqual(storage.read_loans(), [loan])

    def test_tool_cannot_go_out_twice(self):
        loans.checkout("M001", "T1", today=DAY)
        with self.assertRaises(loans.LoanError):
            loans.checkout("M002", "T1", today=DAY)

    def test_unknown_member(self):
        with self.assertRaises(KeyError):
            loans.checkout("M999", "T1", today=DAY)

    def test_return_on_time_is_free(self):
        loans.checkout("M002", "T1", today=DAY)
        loan, fee = loans.return_tool("T1", today=DAY + timedelta(days=5))
        self.assertEqual(fee, 0)
        self.assertEqual(loan.returned_date, DAY + timedelta(days=5))

    def test_late_return_pays_by_tier(self):
        loans.checkout("M002", "T1", today=DAY)
        late = DAY + timedelta(days=config.LOAN_DAYS + config.GRACE_DAYS + 2)
        _, fee = loans.return_tool("T1", today=late)
        self.assertEqual(fee, 100)

    def test_overdue(self):
        loans.checkout("M001", "T1", today=DAY)
        loans.checkout("M002", "T2", today=DAY + timedelta(days=10))
        due = loans.overdue_loans(today=DAY + timedelta(days=config.LOAN_DAYS + 1))
        self.assertEqual([l.tool_id for l in due], ["T1"])

    def test_open_loans_for(self):
        loans.checkout("M001", "T1", today=DAY)
        loans.checkout("M001", "T2", today=DAY)
        loans.return_tool("T1", today=DAY)
        self.assertEqual([l.tool_id for l in loans.open_loans_for("M001")], ["T2"])


if __name__ == "__main__":
    unittest.main()
