import unittest
from datetime import date, datetime, time, timezone

from shipkit.calendar import BusinessCalendar

# May 2024: Mon 6, Tue 7, Wed 8, Thu 9, Fri 10, Sat 11, Sun 12, Mon 13, Tue 14.
D = lambda day: date(2024, 5, day)  # noqa: E731
PLAIN = BusinessCalendar()
HOLIDAY = BusinessCalendar([D(9)])          # Thursday 9 May is a holiday
FRI_SAT = BusinessCalendar(weekend=(4, 5))  # closed on Friday and Saturday


class AddBusinessDaysTest(unittest.TestCase):
    def test_b1_forward(self):
        self.assertEqual(PLAIN.add_business_days(D(10), 1), D(13))
        self.assertEqual(PLAIN.add_business_days(D(6), 5), D(13))
        self.assertEqual(PLAIN.add_business_days(D(8), 2), D(10))

    def test_b2_start_on_weekend(self):
        self.assertEqual(PLAIN.add_business_days(D(11), 1), D(13))
        self.assertEqual(PLAIN.add_business_days(D(12), 2), D(14))

    def test_b3_zero(self):
        self.assertEqual(PLAIN.add_business_days(D(8), 0), D(8))
        self.assertEqual(PLAIN.add_business_days(D(11), 0), D(13))
        self.assertEqual(HOLIDAY.add_business_days(D(9), 0), D(10))

    def test_b4_backward(self):
        self.assertEqual(PLAIN.add_business_days(D(13), -1), D(10))
        self.assertEqual(PLAIN.add_business_days(D(8), -5), D(1))

    def test_b4_backward_from_weekend(self):
        self.assertEqual(PLAIN.add_business_days(D(11), -1), D(10))
        self.assertEqual(PLAIN.add_business_days(D(12), -2), D(9))

    def test_b5_n_must_be_int(self):
        for n in (True, False, 1.0, "1", None):
            with self.assertRaises(TypeError, msg=repr(n)):
                PLAIN.add_business_days(D(8), n)

    def test_holidays_are_skipped(self):
        self.assertEqual(HOLIDAY.add_business_days(D(8), 1), D(10))
        self.assertEqual(HOLIDAY.add_business_days(D(10), -1), D(8))

    def test_other_weekend(self):
        self.assertEqual(FRI_SAT.add_business_days(D(9), 1), D(12))
        self.assertEqual(FRI_SAT.add_business_days(D(11), 0), D(12))
        self.assertEqual(FRI_SAT.add_business_days(D(12), -1), D(9))


class BusinessDaysBetweenTest(unittest.TestCase):
    def test_b6_start_counts_end_does_not(self):
        self.assertEqual(PLAIN.business_days_between(D(6), D(13)), 5)
        self.assertEqual(PLAIN.business_days_between(D(10), D(11)), 1)
        self.assertEqual(PLAIN.business_days_between(D(10), D(13)), 1)

    def test_b6_weekend_ends(self):
        self.assertEqual(PLAIN.business_days_between(D(11), D(13)), 0)
        self.assertEqual(PLAIN.business_days_between(D(11), D(14)), 1)

    def test_b7_reversed_and_equal(self):
        self.assertEqual(PLAIN.business_days_between(D(13), D(6)), -5)
        self.assertEqual(PLAIN.business_days_between(D(14), D(11)), -1)
        self.assertEqual(PLAIN.business_days_between(D(10), D(10)), 0)

    def test_holidays_and_other_weekend(self):
        self.assertEqual(HOLIDAY.business_days_between(D(6), D(13)), 4)
        self.assertEqual(FRI_SAT.business_days_between(D(12), D(19)), 5)
        self.assertEqual(FRI_SAT.business_days_between(D(9), D(12)), 1)


class ShipDateTest(unittest.TestCase):
    def test_b8_before_cutoff_same_day(self):
        self.assertEqual(PLAIN.ship_date(datetime(2024, 5, 8, 13, 59)), D(8))
        self.assertEqual(PLAIN.ship_date(datetime(2024, 5, 8, 9, 29), time(9, 30)), D(8))

    def test_b9_at_or_after_cutoff_next_business_day(self):
        self.assertEqual(PLAIN.ship_date(datetime(2024, 5, 8, 14, 0)), D(9))
        self.assertEqual(PLAIN.ship_date(datetime(2024, 5, 8, 9, 30), time(9, 30)), D(9))
        self.assertEqual(PLAIN.ship_date(datetime(2024, 5, 10, 15, 0)), D(13))
        self.assertEqual(HOLIDAY.ship_date(datetime(2024, 5, 8, 14, 0)), D(10))

    def test_b10_non_business_day(self):
        self.assertEqual(PLAIN.ship_date(datetime(2024, 5, 11, 9, 0)), D(13))
        self.assertEqual(HOLIDAY.ship_date(datetime(2024, 5, 9, 9, 0)), D(10))
        self.assertEqual(FRI_SAT.ship_date(datetime(2024, 5, 10, 9, 0)), D(12))

    def test_b11_aware_datetime_refused(self):
        with self.assertRaises(ValueError):
            PLAIN.ship_date(datetime(2024, 5, 8, 9, 0, tzinfo=timezone.utc))


if __name__ == "__main__":
    unittest.main()
