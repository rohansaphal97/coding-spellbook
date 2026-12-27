import unittest
from decimal import Decimal

from shipkit import packing as P
from shipkit.models import Box, Item

D = Decimal


def box(name, l, w, h, cost="1.00", tare="0.10", max_gross="10", active=True):
    return Box(name, D(l), D(w), D(h), D(tare), D(max_gross), D(cost), active=active)


def item(l, w, h, kg="1"):
    return Item("SKU", D(l), D(w), D(h), D(kg))


class FitTest(unittest.TestCase):
    def test_p1_item_may_be_turned(self):
        b = box("A", 12, 32, 7)
        self.assertIs(P.choose_box(item(5, 30, 10), [b]), b)

    def test_p1_exactly_equal_fits(self):
        b = box("A", 12, 12, 12)
        self.assertIs(P.choose_box(item(10, 10, 10), [b]), b)
        self.assertIsNone(P.choose_box(item(10, 10, 10), [box("B", 12, 12, "11.9")]))

    def test_p1_padding_on_both_ends(self):
        self.assertIsNone(P.choose_box(item(10, 10, 10), [box("A", 11, 11, 11)]))
        b = box("B", 14, 14, 14)
        self.assertIs(P.choose_box(item(10, 10, 10), [b], D(2)), b)
        self.assertIsNone(P.choose_box(item(10, 10, 10), [box("C", 14, 14, "13.9")], D(2)))

    def test_p1_zero_padding(self):
        b = box("A", 10, 10, 10)
        self.assertIs(P.choose_box(item(10, 10, 10), [b], D(0)), b)


class WeightTest(unittest.TestCase):
    def test_p2_gross_weight_at_limit_is_allowed(self):
        b = box("A", 50, 50, 50, tare="0.15", max_gross="5")
        self.assertIs(P.choose_box(item(10, 10, 10, "4.85"), [b]), b)

    def test_p2_tare_counts(self):
        b = box("A", 50, 50, 50, tare="0.15", max_gross="5")
        self.assertIsNone(P.choose_box(item(10, 10, 10, "4.9"), [b]))


class ChoiceTest(unittest.TestCase):
    def test_p3_inactive_boxes_never_chosen(self):
        off = box("OFF", 50, 50, 50, cost="0.10", active=False)
        on = box("ON", 50, 50, 50, cost="0.90")
        self.assertIs(P.choose_box(item(10, 10, 10), [off, on]), on)
        self.assertIsNone(P.choose_box(item(10, 10, 10), [off]))

    def test_p4_cheapest_wins_over_smaller(self):
        small_dear = box("SMALL", 20, 20, 20, cost="2.00")
        big_cheap = box("BIG", 60, 60, 60, cost="1.00")
        self.assertIs(P.choose_box(item(10, 10, 10), [small_dear, big_cheap]), big_cheap)

    def test_p4_equal_cost_smaller_volume(self):
        big = box("BIG", 60, 60, 60)
        small = box("SMALL", 20, 20, 20)
        self.assertIs(P.choose_box(item(10, 10, 10), [big, small]), small)
        self.assertIs(P.choose_box(item(10, 10, 10), [small, big]), small)

    def test_p4_full_tie_first_in_list(self):
        first = box("FIRST", 20, 30, 40)
        second = box("SECOND", 40, 30, 20)
        self.assertIs(P.choose_box(item(10, 10, 10), [first, second]), first)
        self.assertIs(P.choose_box(item(10, 10, 10), [second, first]), second)

    def test_p5_nothing_fits(self):
        self.assertIsNone(P.choose_box(item(100, 10, 10), [box("A", 50, 50, 50)]))
        self.assertIsNone(P.choose_box(item(10, 10, 10), []))

    def test_standard_boxes(self):
        self.assertEqual(P.choose_box(item(12, 9, 10, "0.5"), P.STANDARD_BOXES).name, "M")
        self.assertEqual(P.choose_box(item(8, 95, 8, "2"), P.STANDARD_BOXES).name, "TUBE")
        self.assertEqual(P.choose_box(item(40, 30, 20, "4"), P.STANDARD_BOXES).name, "L")


class ArgumentTest(unittest.TestCase):
    def test_p6_negative_padding(self):
        with self.assertRaises(ValueError):
            P.choose_box(item(10, 10, 10), [box("A", 50, 50, 50)], D("-0.5"))

    def test_p6_float_padding(self):
        with self.assertRaises(TypeError):
            P.choose_box(item(10, 10, 10), [box("A", 50, 50, 50)], 1.0)

    def test_p7_boxes_list_unchanged(self):
        boxes = [box("C", 60, 60, 60, cost="3.00"), box("A", 20, 20, 20, cost="1.00"),
                 box("B", 40, 40, 40, cost="2.00")]
        before = list(boxes)
        P.choose_box(item(10, 10, 10), boxes)
        self.assertEqual([b.name for b in boxes], [b.name for b in before])


if __name__ == "__main__":
    unittest.main()
