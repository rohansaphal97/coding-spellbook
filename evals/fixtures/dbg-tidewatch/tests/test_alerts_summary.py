import unittest

from tidewatch import alerts, config, summary, window

from helpers import reading, series, utc


class ConfigTest(unittest.TestCase):
    def test_defaults(self):
        cfg = config.load()
        self.assertEqual(cfg["thresholds"]["wind"]["alarm"], 90.0)

    def test_override_scalar(self):
        self.assertEqual(config.load({"repeat_minutes": 15})["repeat_minutes"], 15)

    def test_unknown_key(self):
        with self.assertRaises(config.ConfigError):
            config.load({"thresholds": {"snow": {"warn": 1}}})

    def test_warn_above_alarm(self):
        with self.assertRaises(config.ConfigError):
            config.load({"thresholds": {"temp": {"warn": 50.0}}})


class AlertTest(unittest.TestCase):
    def test_levels_and_repeat(self):
        engine = alerts.AlertEngine("gull point")
        batch = [
            reading(ts=utc(2024, 7, 1, 10, 0), value=3.6),
            reading(ts=utc(2024, 7, 1, 10, 10), value=3.7),  # repeat of warn: blocked
            reading(ts=utc(2024, 7, 1, 10, 20), value=4.5),
            reading("Other", ts=utc(2024, 7, 1, 10, 30), value=9.9),
        ]
        fired = engine.evaluate(batch)
        self.assertEqual([(a.level, a.value) for a in fired], [("warn", 3.6), ("alarm", 4.5)])
        self.assertIn("[ALARM] gull point water_level=4.5", alerts.digest(fired))

    def test_threshold(self):
        self.assertEqual(alerts.AlertEngine("x").threshold("wind", "warn"), 75.0)

    def test_empty_digest(self):
        self.assertEqual(alerts.digest([]), "no alerts")


class SummaryTest(unittest.TestCase):
    def test_summary_rows(self):
        rows = summary.summarize(series("Gull Point", utc(2024, 7, 1), 3, value=1.0)
                                 + series("Ørsted Bay", utc(2024, 7, 1), 2, value=2.0))
        self.assertEqual([(r["station"], r["count"]) for r in rows], [("Gull Point", 3), ("Ørsted Bay", 2)])
        self.assertEqual(rows[0]["mean"], 1.01)
        self.assertIn("Gull Point", summary.format_table(rows))

    def test_buckets(self):
        means = window.bucket_means(series("Gull Point", utc(2024, 7, 1, 0, 0), 6, step_minutes=15), 60)
        self.assertEqual([(m[0].hour, m[2]) for m in means], [(0, 4), (1, 2)])


if __name__ == "__main__":
    unittest.main()
