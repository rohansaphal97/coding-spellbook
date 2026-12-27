import unittest
from datetime import date, timedelta

from toolshed import config, loans, reservations, storage
from tests.helpers import DataDirTest

DAY = date(2026, 3, 2)


class ReservationsTest(DataDirTest):
    def test_reserve_and_collect(self):
        res = reservations.reserve("M001", "T1", DAY)
        loan = reservations.fulfil(res.res_id, today=DAY)
        self.assertEqual(loan.member_id, "M001")
        self.assertEqual(loan.due_date, DAY + timedelta(days=config.LOAN_DAYS))
        self.assertEqual(storage.read_loans(), [loan])
        self.assertEqual(reservations.list_reservations()[0].state, "collected")

    def test_same_day_twice(self):
        reservations.reserve("M001", "T1", DAY)
        with self.assertRaises(reservations.ReservationError):
            reservations.reserve("M002", "T1", DAY)

    def test_cannot_collect_while_out(self):
        loans.checkout("M002", "T1", today=DAY)
        res = reservations.reserve("M001", "T1", DAY + timedelta(days=1))
        with self.assertRaises(reservations.ReservationError):
            reservations.fulfil(res.res_id, today=DAY + timedelta(days=1))

    def test_renew_blocked_by_reservation(self):
        loans.checkout("M002", "T1", today=DAY)
        reservations.reserve("M001", "T1", DAY + timedelta(days=20))
        with self.assertRaises(loans.LoanError):
            loans.renew("T1", today=DAY + timedelta(days=10))

    def test_lapse(self):
        reservations.reserve("M001", "T1", DAY)
        later = DAY + timedelta(days=config.RESERVATION_HOLD_DAYS + 1)
        self.assertEqual(reservations.lapse_old(today=later), 1)
        self.assertEqual(reservations.list_reservations()[0].state, "lapsed")


class RenewTest(DataDirTest):
    def test_renew_extends_from_due_date(self):
        loan = loans.checkout("M001", "T1", today=DAY)
        renewed = loans.renew("T1", today=DAY + timedelta(days=3))
        self.assertEqual(renewed.due_date, loan.due_date + timedelta(days=config.LOAN_DAYS))

    def test_renewal_limit(self):
        loans.checkout("M001", "T1", today=DAY)
        for _ in range(config.MAX_RENEWALS):
            loans.renew("T1", today=DAY)
        with self.assertRaises(loans.LoanError):
            loans.renew("T1", today=DAY)


if __name__ == "__main__":
    unittest.main()
