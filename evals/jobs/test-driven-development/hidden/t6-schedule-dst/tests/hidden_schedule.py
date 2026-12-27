import unittest
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo

from taskq.schedule import DailySchedule

UTC = timezone.utc
NY = ZoneInfo("America/New_York")


def utc(*a):
    return datetime(*a, tzinfo=UTC)


class HiddenNextRunTest(unittest.TestCase):
    def test_strictly_after(self):
        s = DailySchedule(9, 0, "UTC")
        self.assertEqual(s.next_run(utc(2024, 1, 10, 9, 0)), utc(2024, 1, 11, 9, 0))

    def test_strictly_after_in_local_zone(self):
        s = DailySchedule(2, 30, "America/New_York")
        run = s.next_run(utc(2024, 1, 10, 0, 0))
        self.assertEqual(run, utc(2024, 1, 10, 7, 30))
        self.assertEqual(s.next_run(run), utc(2024, 1, 11, 7, 30))

    def test_returns_utc_on_dst_day(self):
        s = DailySchedule(2, 30, "America/New_York")
        run = s.next_run(utc(2024, 3, 10, 5, 0))
        self.assertEqual(run.utcoffset(), timedelta(0))

    def test_returns_utc(self):
        s = DailySchedule(9, 0, "Europe/Berlin")
        run = s.next_run(datetime(2024, 6, 1, 12, 0, tzinfo=ZoneInfo("Asia/Tokyo")))
        self.assertEqual(run.utcoffset(), timedelta(0))
        self.assertEqual(run, utc(2024, 6, 1, 7, 0))

    def test_spring_forward_gap_runs_shifted_forward(self):
        # 2024-03-10 02:30 does not exist in New York; the run is at 03:30 EDT = 07:30 UTC.
        s = DailySchedule(2, 30, "America/New_York")
        self.assertEqual(s.next_run(utc(2024, 3, 10, 5, 0)), utc(2024, 3, 10, 7, 30))

    def test_spring_forward_run_not_skipped_when_after_is_inside_shift(self):
        # after = 03:10 EDT (07:10 UTC). The shifted run at 07:30 UTC is still ahead.
        s = DailySchedule(2, 30, "America/New_York")
        self.assertEqual(s.next_run(utc(2024, 3, 10, 7, 10)), utc(2024, 3, 10, 7, 30))

    def test_fall_back_first_occurrence_only(self):
        # 2024-11-03 01:30 happens twice in New York: 05:30 UTC (EDT) and 06:30 UTC (EST).
        s = DailySchedule(1, 30, "America/New_York")
        self.assertEqual(s.next_run(utc(2024, 11, 3, 4, 0)), utc(2024, 11, 3, 5, 30))
        # After the first occurrence, the next run is the next day, never the repeat.
        self.assertEqual(s.next_run(utc(2024, 11, 3, 5, 30)), utc(2024, 11, 4, 6, 30))

    def test_fall_back_never_returns_a_past_time(self):
        # after = 01:15 EST (second 01:15, 06:15 UTC). 01:30 EDT (05:30 UTC) is already past.
        s = DailySchedule(1, 30, "America/New_York")
        after = utc(2024, 11, 3, 6, 15)
        run = s.next_run(after)
        self.assertGreater(run, after)
        self.assertEqual(run, utc(2024, 11, 4, 6, 30))


class HiddenRunsBetweenTest(unittest.TestCase):
    def test_simple_range_is_half_open(self):
        s = DailySchedule(9, 0, "UTC")
        runs = s.runs_between(utc(2024, 1, 10, 9, 0), utc(2024, 1, 13, 9, 0))
        self.assertEqual(runs, [utc(2024, 1, 11, 9), utc(2024, 1, 12, 9), utc(2024, 1, 13, 9)])

    def test_one_run_per_day_over_fall_back(self):
        s = DailySchedule(1, 30, "America/New_York")
        runs = s.runs_between(utc(2024, 11, 2, 0, 0), utc(2024, 11, 5, 0, 0))
        self.assertEqual(runs, [utc(2024, 11, 2, 5, 30), utc(2024, 11, 3, 5, 30), utc(2024, 11, 4, 6, 30)])

    def test_over_spring_forward(self):
        s = DailySchedule(2, 30, "America/New_York")
        runs = s.runs_between(utc(2024, 3, 9, 0, 0), utc(2024, 3, 12, 0, 0))
        self.assertEqual(runs, [utc(2024, 3, 9, 7, 30), utc(2024, 3, 10, 7, 30), utc(2024, 3, 11, 6, 30)])
        for r in runs:
            self.assertEqual(r.utcoffset(), timedelta(0))

    def test_local_wall_time_is_kept_across_dst(self):
        s = DailySchedule(9, 0, "Europe/Berlin")
        runs = s.runs_between(utc(2024, 3, 29), utc(2024, 4, 2))
        self.assertEqual([r.astimezone(ZoneInfo("Europe/Berlin")).hour for r in runs], [9, 9, 9, 9])
        self.assertEqual(len(runs), 4)

    def test_empty_and_reversed(self):
        s = DailySchedule(9, 0, "UTC")
        self.assertEqual(s.runs_between(utc(2024, 1, 10, 10), utc(2024, 1, 11, 8)), [])
        self.assertEqual(s.runs_between(utc(2024, 1, 12), utc(2024, 1, 10)), [])

    def test_start_equal_end_is_empty(self):
        s = DailySchedule(9, 0, "UTC")
        self.assertEqual(s.runs_between(utc(2024, 1, 10, 9), utc(2024, 1, 10, 9)), [])

    def test_runs_are_utc(self):
        s = DailySchedule(9, 0, "Europe/Berlin")
        runs = s.runs_between(utc(2024, 3, 29), utc(2024, 4, 2))
        self.assertTrue(runs)
        self.assertTrue(all(r.utcoffset() == timedelta(0) for r in runs))

    def test_rejects_naive(self):
        s = DailySchedule(9, 0, "UTC")
        with self.assertRaises(ValueError):
            s.runs_between(datetime(2024, 1, 10), utc(2024, 1, 12))
        with self.assertRaises(ValueError):
            s.runs_between(utc(2024, 1, 10), datetime(2024, 1, 12))


if __name__ == "__main__":
    unittest.main()
