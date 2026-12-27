import unittest
from datetime import date, datetime
from zoneinfo import ZoneInfo

from ledgerlite import dunning, report, settings, statements, timeutil
from ledgerlite.catalog import Catalog
from ledgerlite.export import invoices_to_csv
from ledgerlite.fx import RateTable
from ledgerlite.invoice import Customer, Invoice
from ledgerlite.money import Money
from ledgerlite.payments import Account, Payment

from helpers import catalog, invoice, utc

CHI = ZoneInfo("America/Chicago")
CUST = Customer("C-9", "Pier Nine", region="west")

RATES = """day,currency,rate
2024-07-03,EUR,1.0790
2024-07-05,EUR,1.0815
2024-07-08,EUR,1.0840
"""


def _plan_invoice(number, issued, customer=CUST):
    inv = Invoice(number, customer, issued)
    inv.add_item(catalog(), "PLAN-BASIC")
    return inv


class HiddenDaylightSavingTest(unittest.TestCase):
    def test_july_invoices_after_midnight_are_july(self):
        invs = [invoice("INV-7731", issued=utc(2024, 7, 1, 5, 20)), invoice("INV-7732", issued=utc(2024, 7, 1, 5, 45))]
        for inv in invs:
            inv.add_item(catalog(), "PLAN-BASIC")
        self.assertEqual(list(report.monthly_totals(invs)), ["2024-07"])
        self.assertEqual(list(report.tax_by_month(invs)), ["2024-07"])

    def test_issue_and_due_date_in_summer(self):
        inv = invoice("INV-7731", issued=utc(2024, 7, 1, 5, 20))
        self.assertEqual((inv.issue_date(), inv.due_date()), (date(2024, 7, 1), date(2024, 7, 31)))
        self.assertEqual(invoices_to_csv([inv]).splitlines()[1].split(",")[2], "2024-07-01")

    def test_winter_still_correct(self):
        self.assertEqual(timeutil.month_key(utc(2024, 2, 1, 5, 30)), "2024-01")  # Jan 31, 23:30 CST
        self.assertEqual(timeutil.local_date(utc(2024, 1, 15, 6, 0)), date(2024, 1, 15))

    def test_time_zone_setting_read_at_call_time(self):
        old = settings.BUSINESS_TZ_NAME
        try:
            settings.BUSINESS_TZ_NAME = "America/New_York"
            self.assertEqual(timeutil.local_date(utc(2024, 7, 1, 4, 30)), date(2024, 7, 1))
        finally:
            settings.BUSINESS_TZ_NAME = old


class HiddenStatementDatesTest(unittest.TestCase):
    def test_evening_payment_belongs_to_march(self):
        acct = Account(CUST)
        acct.add_invoice(_plan_invoice("INV-1", utc(2024, 3, 5, 15, 0)))
        acct.add_payment(Payment("P-1", "C-9", Money(1000), utc(2024, 4, 1, 2, 0)))  # Mar 31, 21:00 Chicago
        march, april = statements.build_range(acct, date(2024, 3, 1), 2)
        self.assertEqual([line.ref for line in march.lines], ["INV-1", "P-1"])
        self.assertEqual(april.lines, [])
        self.assertEqual(march.closing, april.opening)

    def test_invoice_after_local_midnight_belongs_to_july(self):
        acct = Account(CUST)
        acct.add_invoice(_plan_invoice("INV-7731", utc(2024, 7, 1, 5, 20)))  # Jul 1, 00:20 Chicago
        june, july = statements.build_range(acct, date(2024, 6, 1), 2)
        self.assertEqual(june.lines, [])
        self.assertEqual([line.ref for line in july.lines], ["INV-7731"])

    def test_evening_invoice_stays_in_june(self):
        acct = Account(CUST)
        acct.add_invoice(_plan_invoice("INV-7700", utc(2024, 7, 1, 3, 0)))  # Jun 30, 22:00 Chicago
        june, july = statements.build_range(acct, date(2024, 6, 1), 2)
        self.assertEqual([line.ref for line in june.lines], ["INV-7700"])
        self.assertEqual(july.opening.cents, 2000)


class HiddenDunningTodayTest(unittest.TestCase):
    def _acct(self):
        acct = Account(CUST)
        acct.add_invoice(_plan_invoice("INV-5", utc(2024, 3, 1, 16, 0)))  # due 2024-03-31
        return acct

    def test_days_overdue_uses_business_date(self):
        r = dunning.run([self._acct()], now=utc(2024, 4, 5, 4, 30))  # Apr 4, 23:30 Chicago
        self.assertEqual([x.days_overdue for x in r], [4])

    def test_no_reminder_on_due_date_evening(self):
        self.assertEqual(dunning.run([self._acct()], now=utc(2024, 4, 1, 1, 0),  # Mar 31, 20:00 Chicago
                                     policy=dunning.Policy(grace_days=0)), [])


class HiddenAgingTest(unittest.TestCase):
    def _acct(self):
        acct = Account(CUST)
        acct.add_invoice(_plan_invoice("INV-5", utc(2024, 3, 1, 16, 0)))  # due 2024-03-31
        return acct

    def test_due_today_is_current_in_the_evening(self):
        buckets = report.aging([self._acct()], utc(2024, 4, 1, 3, 0))  # Mar 31, 22:00 Chicago
        self.assertEqual(list(buckets), ["current"])

    def test_bucket_edge_uses_business_date(self):
        buckets = report.aging([self._acct()], utc(2024, 5, 1, 4, 0))  # Apr 30, 23:00 Chicago: 30 days
        self.assertEqual(list(buckets), ["1-30"])

    def test_local_as_of(self):
        buckets = report.aging([self._acct()], datetime(2024, 4, 1, 9, 0, tzinfo=CHI))
        self.assertEqual(list(buckets), ["1-30"])


class HiddenWeekendRateTest(unittest.TestCase):
    def test_saturday_uses_friday(self):
        self.assertEqual(str(RateTable.from_csv(RATES).rate_on("EUR", date(2024, 7, 6))), "1.0815")

    def test_sunday_uses_friday(self):
        self.assertEqual(str(RateTable.from_csv(RATES).rate_on("EUR", date(2024, 7, 7))), "1.0815")

    def test_holiday_uses_day_before(self):
        self.assertEqual(str(RateTable.from_csv(RATES).rate_on("EUR", date(2024, 7, 4))), "1.0790")

    def test_after_last_rate(self):
        self.assertEqual(str(RateTable.from_csv(RATES).rate_on("EUR", date(2024, 7, 10))), "1.0840")

    def test_weekend_invoice_converted_total(self):
        cat = Catalog("EUR")
        cat.set_price("SEAT", "retail", Money(10000, "EUR"))
        inv = Invoice("E-88", CUST, utc(2024, 7, 6, 15, 0), currency="EUR")
        inv.add_item(cat, "SEAT")
        self.assertEqual(inv.converted_total(RateTable.from_csv(RATES)), Money(10815, "USD"))


if __name__ == "__main__":
    unittest.main()
