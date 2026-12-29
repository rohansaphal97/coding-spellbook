import tempfile
import unittest
from pathlib import Path

from meter import db, query
from meter.ingest import ingest_file, read_events

LOG = """# server a
1718000000 u-1 note.create size=10
1718000004 u-1 note.share via=link

1718000010 u-2 note.create size=3
"""


class IngestTest(unittest.TestCase):
    def test_bad_line_goes_to_errors(self):
        errors = []
        events = read_events(["1 u-1 login", "oops"], errors)
        self.assertEqual(len(events), 1)
        self.assertEqual(errors[0][0], 2)

    def test_ingest_twice_is_safe(self):
        con = db.connect()
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "a.log"
            path.write_text(LOG, encoding="utf-8")
            self.assertEqual(ingest_file(con, path), 3)
            ingest_file(con, path)
        self.assertEqual(query.count_by_kind(con, 0), {"note.create": 2, "note.share": 1})


if __name__ == "__main__":
    unittest.main()
