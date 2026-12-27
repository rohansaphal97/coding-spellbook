import os
import tempfile
import unicodedata
import unittest

from tidewatch import api, stations, summary
from tidewatch.ingest import Ingestor
from tidewatch.store import ReadingStore

NFC = unicodedata.normalize("NFC", "Žabljak Pier")
NFD = unicodedata.normalize("NFD", "Žabljak Pier")
BOM = "\ufeff"


def _post(ing, station, ts, value="2.3", unit="m"):
    return ing.post({"station": station, "ts": ts, "value": value, "unit": unit})


class _FileCase(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)

    def write(self, name, text, bom=False):
        path = os.path.join(self._tmp.name, name)
        with open(path, "wb") as fh:
            fh.write(((BOM if bom else "") + text).encode("utf-8"))
        return path


class HiddenStationKeyTest(_FileCase):
    def test_unicode_forms_are_one_key(self):
        self.assertEqual(stations.canonical(NFD), stations.canonical(NFC))
        self.assertEqual(stations.canonical(NFD.upper()), stations.canonical(NFC))

    def test_summary_has_one_row_per_station(self):
        ing = Ingestor(ReadingStore())
        ing.load_file(self.write("a.csv", f"{NFD},2024-07-01T10:00:00Z,2.30,m\n{NFD},2024-07-01T10:10:00Z,2.32,m\n"))
        _post(ing, NFC, "2024-07-01T10:20:00Z")
        rows = api.station_summary(ing.store, {"metric": "water_level"})
        self.assertEqual([(stations.canonical(r["station"]), r["count"]) for r in rows], [(stations.canonical(NFC), 3)])

    def test_station_readings_include_both_vendors(self):
        ing = Ingestor(ReadingStore())
        ing.load_file(self.write("a.csv", f"{NFD},2024-07-01T10:00:00Z,2.30,m\n"))
        _post(ing, NFC, "2024-07-01T10:10:00Z")
        self.assertEqual(len(api.station_readings(ing.store, "Žabljak Pier")), 2)
        self.assertEqual(ing.store.count(NFD), 2)

    def test_byte_order_mark_is_not_part_of_the_name(self):
        ing = Ingestor(ReadingStore())
        ing.load_file(self.write("a.csv", "Gull Point,2024-07-01T10:00:00Z,1.5,m\nGull Point,2024-07-01T10:10:00Z,1.6,m\n",
                                 bom=True))
        rows = summary.summarize(ing.store.query())
        self.assertEqual([(r["station"], r["count"]) for r in rows], [("Gull Point", 2)])


class HiddenPostRetryTest(unittest.TestCase):
    def test_retry_in_upper_case_is_dropped(self):
        ing = Ingestor(ReadingStore())
        _post(ing, NFC, "2024-07-09T12:20:00Z")
        self.assertEqual(_post(ing, NFC.upper(), "2024-07-09T12:20:00Z")["status"], "duplicate")
        self.assertEqual((ing.store.count(), ing.duplicates), (1, 1))

    def test_retry_with_other_offset_is_dropped(self):
        ing = Ingestor(ReadingStore())
        _post(ing, "Gull Point", "2024-07-09T12:20:00Z")
        self.assertEqual(_post(ing, "Gull Point", "2024-07-09T14:20:00+02:00")["status"], "duplicate")

    def test_retry_with_extra_spaces_is_dropped(self):
        ing = Ingestor(ReadingStore())
        _post(ing, "Gull Point", "2024-07-09T12:20:00Z")
        self.assertEqual(_post(ing, "Gull   Point ", "2024-07-09T12:20:00Z")["status"], "duplicate")

    def test_other_metric_is_not_a_duplicate(self):
        ing = Ingestor(ReadingStore())
        _post(ing, "Gull Point", "2024-07-09T12:20:00Z")
        self.assertEqual(_post(ing, "Gull Point", "2024-07-09T12:20:00Z", "40", "kmh")["status"], "stored")

    def test_other_instant_is_not_a_duplicate(self):
        ing = Ingestor(ReadingStore())
        _post(ing, "Gull Point", "2024-07-09T12:20:00Z")
        self.assertEqual(_post(ing, "Gull Point", "2024-07-09T12:20:00+02:00")["status"], "stored")


class HiddenFileDuplicateTest(_FileCase):
    def test_files_with_other_spelling(self):
        ing = Ingestor(ReadingStore())
        ing.load_file(self.write("a.csv", "Gull Point,2024-07-01T10:00:00Z,1.5,m\n"))
        stored, _ = ing.load_file(self.write("b.csv", "GULL POINT,2024-07-01T10:00:00Z,1.5,m\n"))
        self.assertEqual((stored, ing.duplicates), (0, 1))

    def test_file_then_post(self):
        ing = Ingestor(ReadingStore())
        ing.load_file(self.write("a.csv", "Gull Point,2024-07-01T10:00:00Z,1.5,m\n"))
        self.assertEqual(_post(ing, "Gull Point", "2024-07-01T10:00:00Z", "1.5")["status"], "duplicate")

    def test_decomposed_file_then_composed_post(self):
        ing = Ingestor(ReadingStore())
        ing.load_file(self.write("a.csv", f"{NFD},2024-07-01T10:00:00Z,2.30,m\n"))
        self.assertEqual(_post(ing, NFC, "2024-07-01T10:00:00Z")["status"], "duplicate")
        self.assertEqual(ing.store.count(), 1)

    def test_bom_file_then_post(self):
        ing = Ingestor(ReadingStore())
        ing.load_file(self.write("a.csv", "Gull Point,2024-07-01T10:00:00Z,1.5,m\n", bom=True))
        self.assertEqual(_post(ing, "Gull Point", "2024-07-01T10:00:00Z", "1.5")["status"], "duplicate")


if __name__ == "__main__":
    unittest.main()
