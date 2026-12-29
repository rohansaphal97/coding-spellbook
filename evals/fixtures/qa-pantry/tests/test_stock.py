import unittest

from pantry import stock

from helpers import lot


class AddStockTest(unittest.TestCase):
    def test_same_date_grows_the_lot(self):
        items = stock.add_stock([lot(qty=1000)], lot(qty=500))
        self.assertEqual([it.qty for it in items], [1500])

    def test_other_location_is_a_new_lot(self):
        items = stock.add_stock([lot()], lot(location="annex"))
        self.assertEqual(len(items), 2)

    def test_input_list_is_not_changed(self):
        before = [lot()]
        stock.add_stock(before, lot(qty=1))
        self.assertEqual(before[0].qty, 1000)


class RemoveStockTest(unittest.TestCase):
    def test_takes_part_of_one_lot(self):
        items = stock.remove_stock([lot(qty=1000)], "RICE", 400)
        self.assertEqual([it.qty for it in items], [600])

    def test_empty_lot_is_dropped(self):
        self.assertEqual(stock.remove_stock([lot(qty=1000)], "RICE", 1000), [])

    def test_not_enough(self):
        with self.assertRaises(stock.InsufficientStock):
            stock.remove_stock([lot(qty=10)], "RICE", 11)

    def test_other_location_untouched(self):
        items = stock.remove_stock([lot(qty=100), lot(qty=100, location="annex")], "RICE", 100)
        self.assertEqual([(it.location, it.qty) for it in items], [("annex", 100)])


if __name__ == "__main__":
    unittest.main()
