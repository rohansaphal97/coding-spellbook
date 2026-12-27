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

    def test_strictly_after(self):
        # Regression: next_run(last_run) returned last_run, so the job ran twice.
        s = DailySchedule(9, 0, "UTC")
        after = datetime(2024, 1, 10, 9, 0, tzinfo=UTC)
        self.assertEqual(s.next_run(after), datetime(2024, 1, 11, 9, 0, tzinfo=UTC))

    def test_spring_forward_gap(self):
        s = DailySchedule(2, 30, "America/New_York")
        self.assertEqual(s.next_run(datetime(2024, 3, 10, 7, 10, tzinfo=UTC)),
                         datetime(2024, 3, 10, 7, 30, tzinfo=UTC))

    def test_fall_back_never_in_the_past(self):
        s = DailySchedule(1, 30, "America/New_York")
        after = datetime(2024, 11, 3, 6, 15, tzinfo=UTC)
        self.assertEqual(s.next_run(after), datetime(2024, 11, 4, 6, 30, tzinfo=UTC))


class RunsBetweenTest(unittest.TestCase):
    def test_half_open_range(self):
        s = DailySchedule(9, 0, "UTC")
        runs = s.runs_between(datetime(2024, 1, 10, 9, tzinfo=UTC), datetime(2024, 1, 12, 9, tzinfo=UTC))
        self.assertEqual(runs, [datetime(2024, 1, 11, 9, tzinfo=UTC), datetime(2024, 1, 12, 9, tzinfo=UTC)])

    def test_one_run_per_day_over_fall_back(self):
        s = DailySchedule(1, 30, "America/New_York")
        runs = s.runs_between(datetime(2024, 11, 2, tzinfo=UTC), datetime(2024, 11, 5, tzinfo=UTC))
        self.assertEqual(len(runs), 3)

    def test_reversed_range_is_empty(self):
        s = DailySchedule(9, 0, "UTC")
        self.assertEqual(s.runs_between(datetime(2024, 1, 12, tzinfo=UTC), datetime(2024, 1, 10, tzinfo=UTC)), [])

    def test_rejects_naive(self):
        with self.assertRaises(ValueError):
            DailySchedule(9, 0, "UTC").runs_between(datetime(2024, 1, 10), datetime(2024, 1, 12, tzinfo=UTC))


if __name__ == "__main__":
    unittest.main()
