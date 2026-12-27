import random
import unittest
from datetime import timedelta

from tidewatch import gaps, rollup
from tidewatch.alerts import Alert, AlertEngine
from tidewatch.escalation import Escalator
from tidewatch.health import HealthBoard
from tidewatch.store import ReadingStore

from helpers import reading, utc

STATIONS = ["Gull Point", "Île Rouge", "Žabljak Pier"]
START = utc(2024, 7, 3, 0, 0)
END = utc(2024, 7, 5, 0, 0)
OUT_FROM = utc(2024, 7, 3, 9, 0)  # last reading before the outage
OUT_UNTIL = utc(2024, 7, 4, 9, 20)  # first reading after it


def _offline(station, ts):
    return station == "Île Rouge" and OUT_FROM < ts < OUT_UNTIL


def _store(outage=True):
    store = ReadingStore()
    ts = START
    while ts < END:
        for name in STATIONS:
            if not (outage and _offline(name, ts)):
                store.add(reading(name, ts=ts, value=1.0))
        ts += timedelta(minutes=10)
    return store


class HiddenGapTest(unittest.TestCase):
    def test_outage_found_in_mixed_list(self):
        found = gaps.find_gaps(_store().query(start=START, end=END))
        self.assertEqual([(g.station, g.after, g.until, g.missing) for g in found],
                         [("île rouge", OUT_FROM, OUT_UNTIL, 145)])

    def test_short_gaps_in_mixed_list(self):
        rows = []
        for i in range(12):
            ts = utc(2024, 7, 1, 0, 0) + timedelta(minutes=10 * i)
            rows.append(reading("Gull Point", ts=ts))
            if i not in (4, 5):
                rows.append(reading("Žabljak Pier", ts=ts))
        found = gaps.find_gaps(rows)
        self.assertEqual([(g.station, g.missing) for g in found], [("žabljak pier", 2)])

    def test_outage_alone(self):
        found = gaps.find_gaps(_store().query(station="Île Rouge"))
        self.assertEqual([(g.missing, g.minutes) for g in found], [(145, 1460.0)])

    def test_input_order_does_not_matter(self):
        rows = _store().query()
        random.Random(7).shuffle(rows)
        self.assertEqual([(g.station, g.missing) for g in gaps.find_gaps(rows)], [("île rouge", 145)])

    def test_exactly_two_days_silent(self):
        rows = [reading(ts=utc(2024, 7, 1, 6, 0)), reading(ts=utc(2024, 7, 3, 6, 0))]
        self.assertEqual([g.missing for g in gaps.find_gaps(rows)], [287])

    def test_coverage_of_mixed_list(self):
        cov = gaps.coverage(_store(outage=False).query(), START, END)
        self.assertEqual(set(cov.values()), {1.0})
        self.assertEqual(len(cov), 3)


class HiddenHealthTest(unittest.TestCase):
    def _board(self):
        board = HealthBoard(STATIONS)
        board.observe_many(_store().query(end=utc(2024, 7, 3, 9, 1)))
        return board

    def test_silent_minutes_counts_whole_days(self):
        self.assertEqual(self._board().station("Île Rouge").silent_minutes(utc(2024, 7, 4, 9, 5)), 1445)

    def test_stale_a_day_later(self):
        self.assertEqual(self._board().statuses(utc(2024, 7, 4, 9, 5))["île rouge"], "stale")

    def test_recent_reading_is_ok(self):
        self.assertEqual(self._board().statuses(utc(2024, 7, 3, 9, 20))["île rouge"], "ok")


class HiddenRepeatTest(unittest.TestCase):
    def _wind(self, ts, value=95.0):
        return reading("Île Rouge", ts=ts, value=value, unit="kmh")

    def test_alarm_after_outage_is_sent(self):
        engine = AlertEngine("île rouge")
        engine.evaluate([self._wind(utc(2024, 7, 3, 8, 50))])
        fired = engine.evaluate([self._wind(utc(2024, 7, 4, 9, 20))])
        self.assertEqual([a.level for a in fired], ["alarm"])

    def test_alarm_exactly_a_day_later_is_sent(self):
        engine = AlertEngine("île rouge")
        engine.evaluate([self._wind(utc(2024, 7, 3, 8, 50))])
        self.assertEqual(len(engine.evaluate([self._wind(utc(2024, 7, 4, 8, 50))])), 1)

    def test_repeat_within_the_hour_is_blocked(self):
        engine = AlertEngine("île rouge")
        engine.evaluate([self._wind(utc(2024, 7, 3, 8, 50))])
        self.assertEqual(engine.evaluate([self._wind(utc(2024, 7, 3, 9, 30))]), [])


class HiddenEscalationTest(unittest.TestCase):
    def _esc(self, opened):
        esc = Escalator("île rouge")
        esc.notify(Alert("île rouge", "wind", "alarm", 95.0, 90.0, opened))
        return esc

    def test_escalates_across_midnight(self):
        esc = self._esc(utc(2024, 7, 3, 23, 50))
        self.assertEqual(esc.level("wind", utc(2024, 7, 4, 0, 10)), "secondary")

    def test_page_open_since_yesterday_reaches_manager(self):
        esc = self._esc(utc(2024, 7, 3, 9, 0))
        self.assertEqual(esc.pending(utc(2024, 7, 4, 9, 5)), [("wind", "manager")])

    def test_open_since_yesterday_at_a_later_clock_time(self):
        esc = self._esc(utc(2024, 7, 3, 10, 0))
        self.assertEqual(esc.level("wind", utc(2024, 7, 4, 9, 30)), "manager")

    def test_pending_after_midnight(self):
        esc = self._esc(utc(2024, 7, 3, 23, 50))
        self.assertEqual(esc.pending(utc(2024, 7, 4, 0, 40)), [("wind", "manager")])

    def test_same_day(self):
        esc = self._esc(utc(2024, 7, 3, 9, 0))
        self.assertEqual(esc.level("wind", utc(2024, 7, 3, 9, 14)), "primary")


class HiddenRollupTest(unittest.TestCase):
    def test_late_reading_joins_its_day(self):
        rows = [reading(ts=utc(2024, 7, 1, h, 0), value=1.0) for h in range(0, 24, 6)]
        rows += [reading(ts=utc(2024, 7, 2, 1, 0), value=1.0), reading(ts=utc(2024, 7, 1, 23, 0), value=3.0)]
        out = rollup.daily(rows)
        self.assertEqual([(r.day.day, r.count, r.max) for r in out], [(1, 5, 3.0), (2, 1, 1.0)])

    def test_mixed_stations_keep_their_own_values(self):
        rows = []
        for i in range(6):
            ts = utc(2024, 7, 1, 0, 0) + timedelta(minutes=10 * i)
            rows += [reading("Gull Point", ts=ts, value=1.0), reading("Île Rouge", ts=ts, value=5.0)]
        out = {r.station: r for r in rollup.daily(rows)}
        self.assertEqual((out["gull point"].count, out["gull point"].mean), (6, 1.0))
        self.assertEqual((out["île rouge"].count, out["île rouge"].mean), (6, 5.0))

    def test_one_rollup_per_station_and_day(self):
        out = rollup.daily(_store(outage=False).query())
        keyed = rollup.by_key(out)
        self.assertEqual(len(keyed), 6)
        self.assertEqual({r.count for r in out}, {144})

    def test_out_of_order_input(self):
        rows = [reading(ts=utc(2024, 7, 2, 1, 0), value=2.0), reading(ts=utc(2024, 7, 1, 1, 0), value=1.0),
                reading(ts=utc(2024, 7, 2, 2, 0), value=4.0)]
        out = rollup.daily(rows)
        self.assertEqual([(r.day.day, r.count, r.mean) for r in out], [(1, 1, 1.0), (2, 2, 3.0)])


if __name__ == "__main__":
    unittest.main()
