import unittest

from meter import db, rollup
from meter.events import Event


class RollupTest(unittest.TestCase):
    def test_hourly_counts(self):
        events = [Event(7200, "u-1", "login"), Event(7300, "u-2", "login"), Event(10800, "u-1", "login")]
        self.assertEqual(rollup.counts(events), {(7200, "login"): 2, (10800, "login"): 1})

    def test_daily_active_users(self):
        con = db.connect()
        db.insert_events(con, [Event(100, "u-1", "login"), Event(200, "u-1", "note.create"),
                               Event(86400 + 5, "u-2", "login")])
        self.assertEqual(rollup.daily_active_users(con, 0), {0: 1, 86400: 1})


if __name__ == "__main__":
    unittest.main()
