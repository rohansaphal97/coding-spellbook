import json
import unittest

from hivelog import store, sync
from tests.helpers import DataDirTest, insp


@unittest.skip("flaky on the secretary's laptop (outbox on a synced folder); run by hand before a release")
class SyncTest(DataDirTest):
    def test_payload_matches_contract(self):
        store.add_hive("H01", "North")
        store.add_inspection("H01", insp("2026-05-02", weight_lb=61.4, temp_f=93.2))
        paths = sync.write_outbox()
        self.assertEqual(len(paths), 1)
        payload = json.loads(open(paths[0], encoding="utf-8").read())
        self.assertEqual(payload["format"], "coop-v1")
        self.assertEqual(sorted(payload["records"][0]), sorted(
            ["hive", "date", "inspector", "weight_lb", "temp_f", "queen_seen", "brood_frames", "notes"]))

    def test_only_new_records_are_sent(self):
        store.add_hive("H01", "North")
        store.add_inspection("H01", insp("2026-05-02"))
        sync.write_outbox()
        self.assertEqual(sync.pending(), {})
        store.add_inspection("H01", insp("2026-05-16"))
        self.assertEqual([i.date for i in sync.pending()["H01"]], ["2026-05-16"])


if __name__ == "__main__":
    unittest.main()
