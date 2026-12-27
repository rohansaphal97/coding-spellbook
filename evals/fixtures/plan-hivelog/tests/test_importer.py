import unittest

from hivelog import importer, store
from tests.helpers import DataDirTest

CSV = """hive,date,inspector,weight_lb,temp_f,queen,brood_frames,notes
H01,2026-06-06,Ada Example,58.3,93.6,Y,7,
H03,2026-06-06,Ed Demo,35.5,92.2,n,3,new nuc
"""


class ImporterTest(DataDirTest):
    def test_import_creates_hives_and_skips_repeats(self):
        path = self.tmp / "forms.csv"
        path.write_text(CSV, encoding="utf-8")
        self.assertEqual(importer.import_csv(path), (2, 0))
        self.assertFalse(store.get_hive("H03").inspections[0].queen_seen)
        self.assertEqual(importer.import_csv(path), (0, 2))


if __name__ == "__main__":
    unittest.main()
