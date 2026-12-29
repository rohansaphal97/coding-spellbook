import tempfile
import unittest
from pathlib import Path

from shelf.config import load_config


class ConfigTest(unittest.TestCase):
    def test_values_and_defaults(self):
        with tempfile.TemporaryDirectory() as tmp:
            ini = Path(tmp) / "shelf.ini"
            ini.write_text("[server]\nport = 9000\n[storage]\ndata_dir = /srv/shelf\n", encoding="utf-8")
            self.assertEqual(load_config(ini), ("127.0.0.1", 9000, Path("/srv/shelf")))

    def test_missing_file(self):
        with self.assertRaises(FileNotFoundError):
            load_config(Path("/nonexistent/shelf.ini"))


if __name__ == "__main__":
    unittest.main()
