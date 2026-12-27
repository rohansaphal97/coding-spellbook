import unittest
from datetime import timedelta

from tidewatch import alerts, config
from tidewatch.alerts import Alert
from tidewatch.escalation import Escalator
from tidewatch.health import RECENT_SIZE, HealthBoard
from tidewatch.ingest import Ingestor
from tidewatch.store import ReadingStore

from helpers import reading, utc

OVERRIDES = {"breakwater light": {"thresholds": {"wind": {"warn": 45.0, "alarm": 60.0}}, "quiet_hours": [1, 2]}}


def _wind(station, hour, value):
    return reading(station, ts=utc(2024, 7, 1, hour, 0), value=value, unit="kmh")


class HiddenConfigTest(unittest.TestCase):
    def test_override_does_not_change_defaults(self):
        config.for_station("breakwater light", OVERRIDES)
        cfg = config.for_station("gull point", OVERRIDES)
        self.assertEqual(cfg["thresholds"]["wind"], {"warn": 75.0, "alarm": 90.0})
        self.assertEqual(cfg["quiet_hours"], [])

    def test_engines_in_both_orders(self):
        for order in (["breakwater light", "gull point"], ["gull point", "breakwater light"]):
            engines = alerts.engines_for(order, OVERRIDES)
            self.assertEqual(engines["gull point"].threshold("wind", "alarm"), 90.0)
            self.assertEqual(engines["breakwater light"].threshold("wind", "alarm"), 60.0)
            self.assertEqual(engines["gull point"].evaluate([_wind("Gull Point", 10, 62.0)]), [])

    def test_rejected_override_changes_nothing(self):
        with self.assertRaises(config.ConfigError):
            config.load({"thresholds": {"temp": {"warn": 50.0}}})
        self.assertEqual(config.load()["thresholds"]["temp"]["warn"], 35.0)

    def test_changing_a_loaded_config_changes_nothing_else(self):
        cfg = config.load()
        cfg["thresholds"]["water_level"]["warn"] = 0.1
        cfg["quiet_hours"].append(5)
        fresh = config.load()
        self.assertEqual(fresh["thresholds"]["water_level"]["warn"], 3.5)
        self.assertEqual(fresh["quiet_hours"], [])


class HiddenEvaluateTest(unittest.TestCase):
    def test_each_call_returns_only_its_batch(self):
        engine = alerts.AlertEngine("gull point", config.load())
        first = engine.evaluate([reading(ts=utc(2024, 7, 1, 10, 0), value=3.6)])
        second = engine.evaluate([reading(ts=utc(2024, 7, 1, 12, 0), value=4.5)])
        self.assertEqual([a.level for a in first], ["warn"])
        self.assertEqual([a.level for a in second], ["alarm"])

    def test_engines_do_not_share_results(self):
        a = alerts.AlertEngine("gull point", config.load())
        b = alerts.AlertEngine("île rouge", config.load())
        a.evaluate([reading(ts=utc(2024, 7, 1, 10, 0), value=4.5)])
        self.assertEqual(b.evaluate([reading("Île Rouge", ts=utc(2024, 7, 1, 10, 0), value=1.0)]), [])

    def test_collect_into_given_list(self):
        engine = alerts.AlertEngine("gull point", config.load())
        bucket = ["x"]
        engine.evaluate([reading(ts=utc(2024, 7, 1, 10, 0), value=4.5)], bucket)
        self.assertEqual(len(bucket), 2)


class HiddenEscalationTest(unittest.TestCase):
    def _alarm(self, station, metric="wind"):
        return Alert(station, metric, "alarm", 99.0, 60.0, utc(2024, 7, 1, 10, 0))

    def test_ack_at_one_station_only(self):
        light, gull = Escalator("breakwater light"), Escalator("gull point")
        light.notify(self._alarm("breakwater light"))
        gull.notify(self._alarm("gull point"))
        self.assertTrue(light.ack("wind"))
        self.assertIsNone(light.level("wind", utc(2024, 7, 1, 10, 20)))
        self.assertEqual(gull.level("wind", utc(2024, 7, 1, 10, 20)), "secondary")

    def test_new_alarm_elsewhere_keeps_ack(self):
        light, gull = Escalator("breakwater light"), Escalator("gull point")
        light.notify(self._alarm("breakwater light", "temp"))
        light.ack("temp")
        gull.notify(self._alarm("gull point", "temp"))
        self.assertIsNone(light.level("temp", utc(2024, 7, 1, 10, 20)))

    def test_ack_then_new_alarm_pages_again(self):
        esc = Escalator("gull point")
        esc.notify(self._alarm("gull point", "water_level"))
        esc.ack("water_level")
        esc.notify(Alert("gull point", "water_level", "alarm", 5.0, 4.2, utc(2024, 7, 1, 12, 0)))
        self.assertEqual(esc.level("water_level", utc(2024, 7, 1, 12, 5)), "primary")


class HiddenHealthTest(unittest.TestCase):
    def test_recent_holds_only_own_readings(self):
        board = HealthBoard(["Gull Point", "Île Rouge"])
        board.observe(reading("Gull Point", ts=utc(2024, 7, 1, 10, 0)))
        board.observe(reading("Île Rouge", ts=utc(2024, 7, 1, 10, 0)))
        board.observe(reading("Île Rouge", ts=utc(2024, 7, 1, 10, 10)))
        self.assertEqual(len(board.station("Gull Point").recent), 1)
        self.assertEqual({r.station for r in board.station("Île Rouge").recent}, {"île rouge"})

    def test_new_board_starts_empty(self):
        HealthBoard(["Gull Point"]).observe(reading("Gull Point"))
        self.assertEqual(len(HealthBoard(["Gull Point"]).station("Gull Point").recent), 0)

    def test_recent_size_per_station(self):
        board = HealthBoard()
        for i in range(RECENT_SIZE + 5):
            ts = utc(2024, 7, 1) + timedelta(minutes=10 * i)
            board.observe(reading("Gull Point", ts=ts))
            board.observe(reading("Île Rouge", ts=ts))
        self.assertEqual(len(board.station("Gull Point").recent), RECENT_SIZE)
        self.assertEqual(board.station("Gull Point").recent[0].ts, utc(2024, 7, 1) + timedelta(minutes=50))


class HiddenIngestTest(unittest.TestCase):
    BODY = {"station": "Gull Point", "ts": "2024-07-01T10:00:00Z", "value": "1.5", "unit": "m"}

    def test_new_ingestor_has_its_own_memory(self):
        Ingestor(ReadingStore()).post(dict(self.BODY))
        second = Ingestor(ReadingStore())
        self.assertEqual(second.post(dict(self.BODY))["status"], "stored")
        self.assertEqual(second.store.count(), 1)

    def test_seen_set_is_not_changed(self):
        archive = set()
        ing = Ingestor(ReadingStore(), seen=archive)
        ing.post(dict(self.BODY, ts="2024-07-01T11:00:00Z"))
        self.assertEqual(archive, set())


if __name__ == "__main__":
    unittest.main()
