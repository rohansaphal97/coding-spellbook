import unittest
from datetime import date

from toolshed import storage
from tests.helpers import DataDirTest


class StorageTest(DataDirTest):
    def test_round_trip(self):
        loan = storage.Loan("L00001", "M001", "T1", date(2026, 3, 2), date(2026, 3, 16))
        storage.append_loan(loan)
        loans = storage.read_loans()
        self.assertEqual(loans, [loan])
        loans[0].returned_date = date(2026, 3, 10)
        storage.rewrite_loans(loans)
        self.assertEqual(storage.read_loans()[0].returned_date, date(2026, 3, 10))

    def test_file_format(self):
        storage.append_loan(storage.Loan("L00001", "M001", "T1", date(2026, 3, 2), date(2026, 3, 16)))
        text = (self.tmp / "loans.db").read_text(encoding="utf-8")
        self.assertEqual(text, "#toolshed-loans v1\nL00001|M001|T1|02/03/2026|16/03/2026|\n")

    def test_unknown_header_is_rejected(self):
        (self.tmp / "loans.db").write_text("#toolshed-loans v9\n", encoding="utf-8")
        with self.assertRaises(storage.StorageError):
            storage.read_loans()

    def test_missing_file_is_empty(self):
        self.assertEqual(storage.read_loans(), [])

    def test_next_loan_id(self):
        loans = [storage.Loan("L00041", "M1", "T", date(2026, 1, 1), date(2026, 1, 15))]
        self.assertEqual(storage.next_loan_id(loans), "L00042")
        self.assertEqual(storage.next_loan_id([]), "L00001")


if __name__ == "__main__":
    unittest.main()
