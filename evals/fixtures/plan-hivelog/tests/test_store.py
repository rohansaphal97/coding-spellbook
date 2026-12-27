import json
import unittest

from hivelog import store
from tests.helpers import DataDirTest, insp


class StoreTest(DataDirTest):
    def test_save_and_reload(self):
        store.add_hive("H01", "North")
        store.add_inspection("H01", insp("2026-05-02", weight_lb=61.4))
        store.save()
        store.reset_cache()
        hive = store.get_hive("H01")
        self.assertEqual(hive.name, "North")
        self.assertEqual(hive.inspections[0].weight_lb, 61.4)

    def test_file_has_schema_version(self):
        store.add_hive("H01", "North")
        store.save()
        raw = json.loads((self.tmp / "data" / "hives.json").read_text(encoding="utf-8"))
        self.assertEqual(raw["schema_version"], 1)

    def test_other_schema_version_is_rejected(self):
        (self.tmp / "data" / "hives.json").write_text('{"schema_version": 2, "hives": {}}', encoding="utf-8")
        with self.assertRaises(store.StoreError):
            store.load()

    def test_same_day_twice_is_rejected(self):
        store.add_hive("H01", "North")
        store.add_inspection("H01", insp("2026-05-02"))
        with self.assertRaises(store.StoreError):
            store.add_inspection("H01", insp("2026-05-02"))

    def test_unknown_hive(self):
        with self.assertRaises(store.StoreError):
            store.get_hive("H99")


if __name__ == "__main__":
    unittest.main()
