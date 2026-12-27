import unittest
from datetime import date, datetime
from decimal import Decimal

from shipkit.calendar import BusinessCalendar
from shipkit.errors import InvalidParcel
from shipkit.models import Address, Item, Order
from shipkit.orders import manifest_row, plan_shipment

D = Decimal
HOME = Address("Ann Example", "Damrak 1", "Amsterdam", "1012 AB", "NL")


class PlanTest(unittest.TestCase):
    def test_single_item_order(self):
        order = Order("ORD-1", HOME, [Item("MUG-1", D(12), D(9), D(10), D("0.5"))],
                      placed_at=datetime(2024, 5, 11, 10, 0))
        plan = plan_shipment(order, BusinessCalendar())
        self.assertEqual(plan.box.name, "S")
        self.assertEqual(plan.parcel.weight_kg, D("0.65"))
        self.assertEqual(plan.quote.total, D("5.35"))
        self.assertEqual(plan.ship_on, date(2024, 5, 13))
        row = manifest_row(plan, order)
        self.assertEqual(row["postcode"], "1012 AB")
        self.assertEqual(row["price"], D("5.35"))

    def test_multi_item_orders_are_refused(self):
        item = Item("MUG-1", D(12), D(9), D(10), D("0.5"))
        with self.assertRaises(InvalidParcel):
            plan_shipment(Order("ORD-2", HOME, [item, item]), BusinessCalendar())


if __name__ == "__main__":
    unittest.main()
