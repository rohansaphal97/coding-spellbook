import io
import json
import os
import tempfile
import unittest

from seedvault.app import SeedApp
from seedvault.catalog import create_db
from seedvault.config import Settings


def call(app, path, method="GET", query=""):
    seen = {}

    def start(status, headers):
        seen["code"] = int(status.split()[0])

    env = {"REQUEST_METHOD": method, "PATH_INFO": path, "QUERY_STRING": query, "wsgi.input": io.BytesIO()}
    body = b"".join(app(env, start))
    return seen["code"], json.loads(body)


class AppTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.db = os.path.join(self.tmp.name, "s.db")
        create_db(self.db)
        self.app = SeedApp(Settings(db_path=self.db))

    def tearDown(self):
        self.tmp.cleanup()

    def test_health(self):
        self.assertEqual(call(self.app, "/healthz"), (200, {"status": "ok"}))
        broken = SeedApp(Settings(db_path=os.path.join(self.tmp.name, "missing.db")))
        self.assertEqual(call(broken, "/healthz")[0], 503)

    def test_list_filter(self):
        self.assertEqual(len(call(self.app, "/varieties")[1]), 4)
        self.assertEqual([v["name"] for v in call(self.app, "/varieties", query="crop=bean")[1]], ["Blue Heron"])

    def test_take(self):
        self.assertEqual(call(self.app, "/varieties/3/take", method="POST"), (200, {"packets": 5}))
        self.assertEqual(call(self.app, "/varieties/4/take", method="POST")[0], 409)
        self.assertEqual(call(self.app, "/varieties/3/take")[0], 405)

    def test_not_found(self):
        self.assertEqual(call(self.app, "/varieties/99")[0], 404)
        self.assertEqual(call(self.app, "/nope")[0], 404)


if __name__ == "__main__":
    unittest.main()
