import unittest
from datetime import date

from ledgerlite import report
from ledgerlite.export import invoices_to_csv

from helpers import catalog, invoice, utc


def _invoices():
    a = invoice("A", issued=utc(2024, 3, 10, 12, 0))
    a.add_item(catalog(), "PLAN-PRO", 2)
    b = invoice("B", region="west", issued=utc(2024, 3, 20, 12, 0))
    b.add_item(catalog(), "PLAN-BASIC")
    c = invoice("C", region="west", issued=utc(2024, 4, 2, 12, 0))
    c.add_item(catalog(), "SEAT", 3)
    return [a, b, c]


class ReportTest(unittest.TestCase):
    def test_iter_pages(self):
        pages = list(report.iter_pages(list(range(7)), 3))
        self.assertEqual(pages, [[0, 1, 2], [3, 4, 5], [6]])
        self.assertEqual(report.page_count(7, 3), 3)

    def test_monthly_totals(self):
        totals = report.monthly_totals(_invoices())
        self.assertEqual(list(totals), ["2024-03", "2024-04"])
        self.assertEqual(totals["2024-03"].cents, 10825 + 2000)
        self.assertEqual(totals["2024-04"].cents, 2400)

    def test_revenue_by_customer(self):
        self.assertEqual(report.revenue_by_customer(_invoices())["C-B"].cents, 2000)

    def test_overdue(self):
        self.assertEqual([i.number for i in report.overdue(_invoices(), date(2024, 4, 15))], ["A"])


class ExportTest(unittest.TestCase):
    def test_csv(self):
        lines = invoices_to_csv(_invoices()[:1]).splitlines()
        self.assertEqual(lines[0], "number,customer,issue_date,due_date,subtotal,discount,tax,total")
        self.assertEqual(lines[1], "A,Customer A,2024-03-10,2024-04-09,100.00,0.00,8.25,108.25")


if __name__ == "__main__":
    unittest.main()
