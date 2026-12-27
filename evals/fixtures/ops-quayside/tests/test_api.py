import io
import json
import os
import tempfile
import unittest

from quayside.api.app import make_app
from quayside.core import db
from quayside.core.config import load_settings


def call(app, path, method="GET", body=None, token=None):
    seen = {}

    def start(status, headers):
        seen["code"] = int(status.split()[0])

    data = json.dumps(body).encode() if body is not None else b""
    env = {"REQUEST_METHOD": method, "PATH_INFO": path, "QUERY_STRING": "", "wsgi.input": io.BytesIO(data),
           "CONTENT_LENGTH": str(len(data))}
    if token:
        env["HTTP_AUTHORIZATION"] = f"Bearer {token}"
    out = b"".join(app(env, start))
    return seen["code"], json.loads(out)


class ApiTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.db = os.path.join(self.tmp.name, "q.db")
        db.init_db(self.db)
        self.app = make_app(load_settings("api", {"QUAYSIDE_DB_PATH": self.db, "QUAYSIDE_API_TOKEN": "test-tok"}))

    def tearDown(self):
        self.tmp.cleanup()

    def test_probes(self):
        self.assertEqual(call(self.app, "/healthz")[0], 200)
        self.assertEqual(call(self.app, "/readyz")[0], 200)
        broken = make_app(load_settings("api", {"QUAYSIDE_DB_PATH": os.path.join(self.tmp.name, "no", "x.db"),
                                                "QUAYSIDE_API_TOKEN": "t"}))
        self.assertEqual(call(broken, "/readyz")[0], 503)
        self.assertEqual(call(broken, "/healthz")[0], 200)

    def test_post_needs_token(self):
        rows = [{"berth": "B1", "t": "2026-05-01T06:00:00Z", "occupied": True}]
        self.assertEqual(call(self.app, "/readings", "POST", rows)[0], 401)
        self.assertEqual(call(self.app, "/readings", "POST", rows, token="test-tok"), (200, {"stored": 1}))
        self.assertEqual(len(call(self.app, "/readings")[1]), 1)


if __name__ == "__main__":
    unittest.main()
