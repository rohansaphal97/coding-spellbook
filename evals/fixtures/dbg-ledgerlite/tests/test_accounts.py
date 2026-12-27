import unittest

from ledgerlite import dunning, statements
from ledgerlite.money import Money
from ledgerlite.payments import Account, CreditNote, Payment, number_key

from helpers import catalog, invoice, utc


def _account():
    a = invoice("INV-1", issued=utc(2024, 3, 5, 15, 0))
    a.add_item(catalog(), "PLAN-PRO", 2)  # 108.25
    b = invoice("INV-2", issued=utc(2024, 3, 12, 15, 0), customer=a.customer)
    b.add_item(catalog(), "PLAN-BASIC")  # 21.65
    acct = Account(a.customer)
    acct.add_invoice(a)
    acct.add_invoice(b)
    return acct


class NumberKeyTest(unittest.TestCase):
    def test_numeric_order(self):
        self.assertLess(number_key("INV-998"), number_key("INV-1010"))
        self.assertEqual(number_key("INV-0042"), ("INV-", 42))


class AccountTest(unittest.TestCase):
    def test_payment_goes_to_oldest_first(self):
        acct = _account()
        acct.add_payment(Payment("P-1", acct.customer.id, Money(5000), utc(2024, 3, 20, 15, 0)))
        due = acct.balances()
        self.assertEqual(due["INV-1"].cents, 10825 - 5000)
        self.assertEqual(due["INV-2"].cents, 2165)

    def test_overpayment_stays_as_credit(self):
        acct = _account()
        acct.add_payment(Payment("P-1", acct.customer.id, Money(20000), utc(2024, 3, 20, 15, 0)))
        self.assertEqual([inv.number for inv in acct.open_invoices()], [])
        self.assertEqual(acct.unapplied().cents, 20000 - 10825 - 2165)
        self.assertEqual(acct.balance().cents, -(20000 - 10825 - 2165))

    def test_credit_note_reduces_named_invoice(self):
        acct = _account()
        acct.add_credit(CreditNote("CN-1", acct.customer.id, Money(1000), utc(2024, 3, 15, 15, 0), "INV-2"))
        due = acct.balances()
        self.assertEqual(due["INV-2"].cents, 1165)
        self.assertEqual(due["INV-1"].cents, 10825)

    def test_wrong_customer_rejected(self):
        acct = _account()
        with self.assertRaises(ValueError):
            acct.add_payment(Payment("P-9", "someone-else", Money(100), utc(2024, 3, 20, 15, 0)))


class StatementTest(unittest.TestCase):
    def test_march_statement(self):
        acct = _account()
        acct.add_payment(Payment("P-1", acct.customer.id, Money(5000), utc(2024, 3, 20, 15, 0)))
        st = statements.build(acct, 2024, 3)
        self.assertEqual(st.opening.cents, 0)
        self.assertEqual([line.ref for line in st.lines], ["INV-1", "INV-2", "P-1"])
        self.assertEqual(st.closing.cents, 10825 + 2165 - 5000)

    def test_closing_is_next_opening(self):
        acct = _account()
        acct.add_payment(Payment("P-1", acct.customer.id, Money(5000), utc(2024, 4, 10, 15, 0)))
        march, april = statements.build_range(acct, utc(2024, 3, 1).date(), 2)
        self.assertEqual(march.closing, april.opening)
        self.assertEqual(april.closing.cents, 10825 + 2165 - 5000)
        self.assertIn("closing", april.format())


class DunningTest(unittest.TestCase):
    def test_stage_for(self):
        self.assertIsNone(dunning.stage_for(0))
        self.assertEqual(dunning.stage_for(1), "reminder")
        self.assertEqual(dunning.stage_for(15), "second notice")
        self.assertEqual(dunning.stage_for(30), "final notice")

    def test_stages_over_time(self):
        acct = _account()  # INV-1 due 2024-04-04, INV-2 due 2024-04-11
        self.assertEqual(dunning.run([acct], now=utc(2024, 4, 6, 18, 0)), [])  # within 3 grace days
        first = dunning.run([acct], now=utc(2024, 4, 10, 18, 0))[0]
        self.assertEqual((first.stage, first.days_overdue, first.invoice_numbers), ("reminder", 6, ("INV-1",)))
        later = dunning.run([acct], now=utc(2024, 5, 10, 18, 0))[0]
        self.assertEqual(later.stage, "final notice")
        self.assertEqual(later.invoice_numbers, ("INV-1", "INV-2"))
        self.assertEqual(later.amount_due.cents, 10825 + 2165)

    def test_paid_invoice_gets_no_reminder(self):
        acct = _account()
        acct.add_payment(Payment("P-1", acct.customer.id, Money(10825), utc(2024, 3, 20, 15, 0)))
        r = dunning.run([acct], now=utc(2024, 4, 20, 18, 0))[0]
        self.assertEqual(r.invoice_numbers, ("INV-2",))


if __name__ == "__main__":
    unittest.main()
