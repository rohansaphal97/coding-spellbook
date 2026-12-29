import tempfile
import unittest
from pathlib import Path

from pantry import store

from helpers import lot


class StoreTest(unittest.TestCase):
    def test_round_trip(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "pantry.json"
            items = [lot(), lot(sku="BEANS", qty=12, unit="pc", location="annex")]
            store.save(path, items)
            self.assertEqual(store.load(path), items)
            self.assertEqual([p.name for p in Path(tmp).iterdir()], ["pantry.json"])

    def test_missing_file_is_empty(self):
        with tempfile.TemporaryDirectory() as tmp:
            self.assertEqual(store.load(Path(tmp) / "none.json"), [])


if __name__ == "__main__":
    unittest.main()
