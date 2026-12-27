import unittest

from hivelog import alerts, config, store
from tests.helpers import DataDirTest, insp


class AlertsTest(DataDirTest):
    def setUp(self):
        super().setUp()
        store.add_hive("H01", "North")

    def test_weight_drop(self):
        store.add_inspection("H01", insp("2026-05-02", weight_lb=60.0))
        store.add_inspection("H01", insp("2026-05-16", weight_lb=60.0 - config.ALERT_DROP_LB - 0.5))
        msgs = alerts.check_hive(store.get_hive("H01"))
        self.assertEqual(len(msgs), 1)
        self.assertIn("weight dropped 4.5 lb", msgs[0])

    def test_small_drop_is_quiet(self):
        store.add_inspection("H01", insp("2026-05-02", weight_lb=60.0))
        store.add_inspection("H01", insp("2026-05-16", weight_lb=57.0))
        self.assertEqual(alerts.check_hive(store.get_hive("H01")), [])

    def test_chill(self):
        store.add_inspection("H01", insp("2026-05-02", temp_f=config.CHILL_TEMP_F - 1))
        self.assertEqual(len(alerts.check_hive(store.get_hive("H01"))), 1)

    def test_alert_is_raised_once(self):
        store.add_inspection("H01", insp("2026-05-02", temp_f=80.0))
        self.assertEqual(len(alerts.new_alerts()), 1)
        self.assertEqual(alerts.new_alerts(), [])


if __name__ == "__main__":
    unittest.main()
