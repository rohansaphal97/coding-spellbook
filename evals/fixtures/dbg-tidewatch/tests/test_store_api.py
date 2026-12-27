import unittest

from tidewatch import api, export
from tidewatch.store import ReadingStore

from helpers import reading, series, utc


def _store():
    store = ReadingStore()
    store.add_many(series("Gull Point", utc(2024, 7, 1, 0, 0), 12))
    store.add_many(series("Ørsted Bay", utc(2024, 7, 1, 0, 5), 12))
    return store


class StoreTest(unittest.TestCase):
    def test_count_and_query(self):
        store = _store()
        self.assertEqual(store.count(), 24)
        self.assertEqual(store.count("gull point"), 12)
        rows = store.query(station="Ørsted Bay", start=utc(2024, 7, 1, 1, 0), end=utc(2024, 7, 1, 1, 30))
        self.assertEqual(len(rows), 3)

    def test_out_of_order_insert_is_sorted(self):
        store = ReadingStore()
        store.add(reading(ts=utc(2024, 7, 1, 12)))
        store.add(reading(ts=utc(2024, 7, 1, 11)))
        self.assertEqual([r.ts.hour for r in store.query()], [11, 12])


class ApiTest(unittest.TestCase):
    def test_pages(self):
        store = _store()
        first = api.list_readings(store, {"limit": "10"})
        self.assertEqual(len(first["items"]), 10)
        self.assertIsNotNone(first["next_cursor"])
        second = api.list_readings(store, {"limit": "10", "cursor": first["next_cursor"]})
        third = api.list_readings(store, {"limit": "10", "cursor": second["next_cursor"]})
        self.assertEqual(len(third["items"]), 4)
        self.assertIsNone(third["next_cursor"])

    def test_bad_cursor(self):
        with self.assertRaises(api.BadRequest):
            api.list_readings(_store(), {"cursor": "!!"})

    def test_post_reading(self):
        store = ReadingStore()
        out = api.post_reading(store, {"station": "Gull Point", "ts": "2024-07-01T10:00:00Z", "value": "20", "unit": "kn"})
        self.assertEqual(out["value"], 37.04)
        self.assertEqual(store.count(), 1)

    def test_post_missing_field(self):
        with self.assertRaises(api.BadRequest):
            api.post_reading(ReadingStore(), {"station": "x"})

    def test_station_readings(self):
        self.assertEqual(len(api.station_readings(_store(), "GULL POINT")), 12)


class ExportTest(unittest.TestCase):
    def test_export_has_every_row(self):
        text = export.export_csv(_store(), page_size=5)
        lines = text.splitlines()
        self.assertEqual(lines[0], "station,ts,metric,value,unit")
        self.assertEqual(len(lines), 25)


if __name__ == "__main__":
    unittest.main()
