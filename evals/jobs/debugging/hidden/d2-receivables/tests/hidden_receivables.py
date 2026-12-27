import unittest
from datetime import date
from unittest import mock

from ledgerlite import dunning, report, statements
from ledgerlite.export import invoices_to_csv
from ledgerlite.invoice import Customer, Invoice
from ledgerlite.money import Money
from ledgerlite.payments import Account, CreditNote, Payment

from helpers import catalog, utc

C204 = Customer("C-204", "Harbor Supply", region="west")
C311 = Customer("C-311", "Dockside Cafe", region="west", terms_days=0)


def _inv(number, customer, issued, sku="PLAN-PRO", qty=1):
    inv = Invoice(number, customer, issued)
    inv.add_item(catalog(), sku, qty)
    return inv


def _account(customer, *invoices):
    acct = Account(customer)
    for inv in invoices:
        acct.add_invoice(inv)
    return acct


class HiddenPaymentTermsTest(unittest.TestCase):
    def test_due_on_receipt_due_date(self):
        inv = _inv("INV-2207", C311, utc(2024, 3, 4, 16, 0))
        self.assertEqual(inv.due_date(), date(2024, 3, 4))

    def test_default_terms(self):
        inv = _inv("INV-1", Customer("C-1", "One"), utc(2024, 3, 4, 16, 0))
        self.assertEqual(inv.due_date(), date(2024, 4, 3))

    def test_explicit_terms(self):
        inv = _inv("INV-2", Customer("C-2", "Two", terms_days=10), utc(2024, 3, 4, 16, 0))
        self.assertEqual(inv.due_date(), date(2024, 3, 14))

    def test_due_on_receipt_export(self):
        line = invoices_to_csv([_inv("INV-2207", C311, utc(2024, 3, 4, 16, 0))]).splitlines()[1]
        self.assertEqual(line.split(",")[2:4], ["2024-03-04", "2024-03-04"])

    def test_due_on_receipt_overdue_report(self):
        inv = _inv("INV-2207", C311, utc(2024, 3, 4, 16, 0))
        self.assertEqual(report.overdue([inv], date(2024, 3, 5)), [inv])

    def test_due_on_receipt_reminder_after_grace(self):
        acct = _account(C311, _inv("INV-2207", C311, utc(2024, 3, 4, 16, 0)))
        self.assertEqual(dunning.run([acct], now=utc(2024, 3, 7, 18, 0)), [])
        r = dunning.run([acct], now=utc(2024, 3, 8, 18, 0))[0]
        self.assertEqual((r.stage, r.days_overdue), ("reminder", 4))


class HiddenGraceTest(unittest.TestCase):
    def _acct(self):
        return _account(C204, _inv("INV-5", C204, utc(2024, 3, 1, 16, 0)))  # due 2024-03-31

    def test_zero_grace_reminds_day_after_due(self):
        r = dunning.run([self._acct()], now=utc(2024, 4, 1, 18, 0), policy=dunning.Policy(grace_days=0))
        self.assertEqual([(x.stage, x.days_overdue) for x in r], [("reminder", 1)])

    def test_zero_grace_nothing_on_due_date(self):
        self.assertEqual(dunning.run([self._acct()], now=utc(2024, 3, 31, 18, 0),
                                     policy=dunning.Policy(grace_days=0)), [])

    def test_longer_grace(self):
        acct = self._acct()
        self.assertEqual(dunning.run([acct], now=utc(2024, 4, 5, 18, 0), policy=dunning.Policy(grace_days=5)), [])
        self.assertEqual(len(dunning.run([acct], now=utc(2024, 4, 6, 18, 0), policy=dunning.Policy(grace_days=5))), 1)


class HiddenMinimumAmountTest(unittest.TestCase):
    def _acct(self):
        acct = _account(C204, _inv("INV-5", C204, utc(2024, 3, 1, 16, 0)))  # 50.00, due 2024-03-31
        acct.add_payment(Payment("P-5", "C-204", Money(4700), utc(2024, 3, 20, 15, 0)))  # 3.00 left
        return acct

    def test_zero_minimum_reminds_for_any_amount(self):
        r = dunning.run([self._acct()], now=utc(2024, 4, 10, 18, 0), policy=dunning.Policy(min_amount_cents=0))
        self.assertEqual([x.amount_due.cents for x in r], [300])

    def test_default_minimum_skips_small_amounts(self):
        self.assertEqual(dunning.run([self._acct()], now=utc(2024, 4, 10, 18, 0)), [])

    def test_zero_grace_and_zero_minimum_together(self):
        r = dunning.run([self._acct()], now=utc(2024, 4, 1, 18, 0),
                        policy=dunning.Policy(grace_days=0, min_amount_cents=0))
        self.assertEqual([(x.days_overdue, x.amount_due.cents) for x in r], [(1, 300)])


class HiddenApplicationOrderTest(unittest.TestCase):
    def _acct(self):
        a = _inv("INV-999", C204, utc(2024, 3, 1, 15, 0), "PLAN-BASIC", 15)  # 300.00
        b = _inv("INV-1000", C204, utc(2024, 3, 1, 15, 0), "PLAN-BASIC", 22)  # 440.00 (later in the run)
        return _account(C204, b, a)

    def test_payment_goes_to_lower_number_first(self):
        acct = self._acct()
        acct.add_payment(Payment("P-77", "C-204", Money(50000), utc(2024, 3, 20, 15, 0)))
        due = acct.balances()
        self.assertEqual((due["INV-999"].cents, due["INV-1000"].cents), (0, 44000 - 20000))

    def test_older_invoice_first_even_with_bigger_number(self):
        a = _inv("INV-1000", C204, utc(2024, 2, 28, 15, 0), "PLAN-BASIC", 15)
        b = _inv("INV-999", C204, utc(2024, 3, 2, 15, 0), "PLAN-BASIC", 15)
        acct = _account(C204, b, a)
        acct.add_payment(Payment("P-1", "C-204", Money(30000), utc(2024, 3, 20, 15, 0)))
        self.assertEqual([inv.number for inv in acct.open_invoices()], ["INV-999"])

    def test_reminder_lists_invoices_in_application_order(self):
        r = dunning.run([self._acct()], now=utc(2024, 4, 20, 18, 0))[0]
        self.assertEqual(r.invoice_numbers, ("INV-999", "INV-1000"))

    def test_statement_orders_same_instant_payments_by_number(self):
        acct = self._acct()
        bank_file = utc(2024, 3, 20, 5, 0)
        for ref in ("P-10", "P-9", "P-11"):
            acct.add_payment(Payment(ref, "C-204", Money(1000), bank_file))
        st = statements.build(acct, 2024, 3)
        self.assertEqual([line.ref for line in st.lines], ["INV-999", "INV-1000", "P-9", "P-10", "P-11"])

    def test_statement_orders_same_instant_invoices_by_number(self):
        acct = Account(C204)
        bulk = utc(2024, 3, 1, 15, 0)
        for n in ("INV-10", "INV-9", "INV-11"):
            acct.add_invoice(_inv(n, C204, bulk))
        st = statements.build(acct, 2024, 3)
        self.assertEqual([line.ref for line in st.lines], ["INV-9", "INV-10", "INV-11"])

    def test_statement_orders_same_instant_credit_notes_by_number(self):
        acct = self._acct()
        when = utc(2024, 3, 25, 15, 0)
        for ref in ("CN-10", "CN-9"):
            acct.add_credit(CreditNote(ref, "C-204", Money(500), when))
        st = statements.build(acct, 2024, 3)
        self.assertEqual([line.ref for line in st.lines if line.kind == "credit"], ["CN-9", "CN-10"])


class HiddenStatementBoundaryTest(unittest.TestCase):
    def _acct(self):
        acct = _account(C204, _inv("INV-1", C204, utc(2024, 3, 5, 15, 0)))
        acct.add_payment(Payment("P-1", "C-204", Money(2000), utc(2024, 4, 1, 15, 0)))  # April 1, 10:00 Chicago
        return acct

    def test_closing_equals_next_opening(self):
        march, april = statements.build_range(self._acct(), date(2024, 3, 1), 2)
        self.assertEqual(march.closing, april.opening)

    def test_first_of_month_payment_only_in_its_month(self):
        march, april = statements.build_range(self._acct(), date(2024, 3, 1), 2)
        self.assertEqual([line.ref for line in march.lines], ["INV-1"])
        self.assertEqual([line.ref for line in april.lines], ["P-1"])
        self.assertEqual(april.closing.cents, 5000 - 2000)

    def test_late_evening_payment_stays_in_march(self):
        acct = _account(C204, _inv("INV-1", C204, utc(2024, 3, 5, 15, 0)))
        acct.add_payment(Payment("P-2", "C-204", Money(2000), utc(2024, 4, 1, 2, 0)))  # March 31, 21:00 Chicago
        march, april = statements.build_range(acct, date(2024, 3, 1), 2)
        self.assertEqual([line.ref for line in march.lines], ["INV-1", "P-2"])
        self.assertEqual(march.closing, april.opening)


class HiddenLongRunningWorkerTest(unittest.TestCase):
    def _acct(self):
        return _account(C204, _inv("INV-5", C204, utc(2024, 3, 1, 16, 0)))  # due 2024-03-31

    def test_run_uses_the_time_of_each_call(self):
        acct = self._acct()
        with mock.patch("ledgerlite.timeutil.utcnow", return_value=utc(2024, 4, 10, 18, 0)):
            first = dunning.run([acct])
        with mock.patch("ledgerlite.timeutil.utcnow", return_value=utc(2024, 4, 20, 18, 0)):
            later = dunning.run([acct])
        self.assertEqual([(r.stage, r.days_overdue) for r in first], [("reminder", 10)])
        self.assertEqual([(r.stage, r.days_overdue) for r in later], [("second notice", 20)])

    def test_run_before_due_date_sends_nothing(self):
        with mock.patch("ledgerlite.timeutil.utcnow", return_value=utc(2024, 3, 20, 18, 0)):
            self.assertEqual(dunning.run([self._acct()]), [])


if __name__ == "__main__":
    unittest.main()
