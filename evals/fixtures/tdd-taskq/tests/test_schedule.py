import unittest
from datetime import datetime, timezone

from taskq.schedule import DailySchedule

UTC = timezone.utc


class ScheduleTest(unittest.TestCase):
    def test_later_today(self):
        s = DailySchedule(9, 0, "UTC")
        after = datetime(2024, 1, 10, 8, 0, tzinfo=UTC)
        self.assertEqual(s.next_run(after), datetime(2024, 1, 10, 9, 0, tzinfo=UTC))

    def test_tomorrow_when_time_has_passed(self):
        s = DailySchedule(9, 0, "UTC")
        after = datetime(2024, 1, 10, 10, 0, tzinfo=UTC)
        self.assertEqual(s.next_run(after), datetime(2024, 1, 11, 9, 0, tzinfo=UTC))

    def test_local_zone(self):
        s = DailySchedule(9, 0, "America/New_York")
        after = datetime(2024, 1, 10, 12, 0, tzinfo=UTC)  # 07:00 in New York
        self.assertEqual(s.next_run(after), datetime(2024, 1, 10, 14, 0, tzinfo=UTC))

    def test_rejects_naive(self):
        with self.assertRaises(ValueError):
            DailySchedule(9, 0, "UTC").next_run(datetime(2024, 1, 10))


if __name__ == "__main__":
    unittest.main()
