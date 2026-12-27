import unittest

from quayside.core.config import load_settings


class ConfigTest(unittest.TestCase):
    def test_api_settings(self):
        s = load_settings("api", {"QUAYSIDE_DB_PATH": "x.db", "QUAYSIDE_API_TOKEN": "test-token",
                                  "QUAYSIDE_PORT": "9000"})
        self.assertEqual((s.db_path, s.port, s.api_token), ("x.db", 9000, "test-token"))

    def test_worker_settings(self):
        s = load_settings("worker", {"QUAYSIDE_DB_PATH": "x.db", "QUAYSIDE_SPOOL_DIR": "spool",
                                     "QUAYSIDE_UPSTREAM_TOKEN": "test-upstream"})
        self.assertEqual((s.spool_dir, s.poll_seconds), ("spool", 2.0))


if __name__ == "__main__":
    unittest.main()
