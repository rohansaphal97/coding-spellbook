import unittest
from datetime import date

from shipkit.calendar import BusinessCalendar, dutch_holidays


class BusinessDayTest(unittest.TestCase):
    def test_weekend_and_holidays(self):
        cal = BusinessCalendar([date(2024, 5, 9)])
        self.assertTrue(cal.is_business_day(date(2024, 5, 8)))     # Wednesday
        self.assertFalse(cal.is_business_day(date(2024, 5, 9)))    # holiday
        self.assertFalse(cal.is_business_day(date(2024, 5, 11)))   # Saturday

    def test_other_weekend(self):
        cal = BusinessCalendar(weekend=(4, 5))
        self.assertFalse(cal.is_business_day(date(2024, 5, 10)))   # Friday
        self.assertTrue(cal.is_business_day(date(2024, 5, 12)))    # Sunday

    def test_observed_holidays(self):
        cal = BusinessCalendar([date(2027, 12, 25), date(2027, 12, 26)])
        self.assertFalse(cal.is_business_day(date(2027, 12, 24)))  # Saturday holiday -> Friday
        self.assertFalse(cal.is_business_day(date(2027, 12, 27)))  # Sunday holiday -> Monday
        self.assertTrue(cal.is_business_day(date(2027, 12, 28)))

    def test_observe_off(self):
        cal = BusinessCalendar([date(2027, 12, 25)], observe=False)
        self.assertTrue(cal.is_business_day(date(2027, 12, 24)))

    def test_next_and_previous_business_day(self):
        cal = BusinessCalendar()
        self.assertEqual(cal.next_business_day(date(2024, 5, 11)), date(2024, 5, 13))
        self.assertEqual(cal.next_business_day(date(2024, 5, 13)), date(2024, 5, 13))
        self.assertEqual(cal.previous_business_day(date(2024, 5, 12)), date(2024, 5, 10))

    def test_business_days_in_month(self):
        cal = BusinessCalendar(dutch_holidays(2024))
        self.assertEqual(len(cal.business_days_in_month(2024, 5)), 22)

    def test_bad_weekend(self):
        with self.assertRaises(ValueError):
            BusinessCalendar(weekend=range(7))


if __name__ == "__main__":
    unittest.main()
