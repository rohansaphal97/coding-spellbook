"""The WSGI application of the api."""

from __future__ import annotations

import hmac
import json
import logging
import sqlite3
from typing import Callable, Iterable

from quayside.core import db
from quayside.core.config import Settings

log = logging.getLogger("quayside.api")
STATUS = {200: "200 OK", 400: "400 Bad Request", 401: "401 Unauthorized", 404: "404 Not Found",
          500: "500 Internal Server Error", 503: "503 Service Unavailable"}


class App:
    def __init__(self, settings: Settings):
        self.settings = settings
        self.draining = False  # set on SIGTERM: /readyz answers 503

    def ready(self) -> bool:
        try:
            with db.connect(self.settings.db_path) as conn:
                conn.execute("SELECT 1 FROM readings LIMIT 1").fetchall()
            return True
        except sqlite3.Error:
            return False

    def route(self, method: str, path: str, query: dict, environ: dict) -> tuple[int, object]:
        if path == "/healthz":
            return 200, {"status": "ok"}
        if path == "/readyz":
            if self.draining:
                return 503, {"status": "draining"}
            return (200, {"status": "ready"}) if self.ready() else (503, {"status": "not ready"})
        if path == "/readings" and method == "GET":
            sql, args = "SELECT berth, t, occupied FROM readings", ()
            if "berth" in query:
                sql, args = sql + " WHERE berth = ?", (query["berth"],)
            with db.connect(self.settings.db_path) as conn:
                return 200, [dict(r) for r in conn.execute(sql + " ORDER BY t", args)]
        if path == "/readings" and method == "POST":
            sent = environ.get("HTTP_AUTHORIZATION", "")
            if not hmac.compare_digest(sent, f"Bearer {self.settings.api_token}"):
                return 401, {"error": "unauthorized"}
            size = int(environ.get("CONTENT_LENGTH") or 0)
            try:
                rows = json.loads(environ["wsgi.input"].read(size) or b"[]")
                with db.connect(self.settings.db_path) as conn:
                    for r in rows:
                        db.upsert(conn, str(r["berth"]), str(r["t"]), bool(r["occupied"]))
            except (ValueError, KeyError, TypeError):
                return 400, {"error": "bad readings"}
            return 200, {"stored": len(rows)}
        return 404, {"error": "not found"}

    def __call__(self, environ: dict, start_response: Callable) -> Iterable[bytes]:
        query = dict(p.split("=", 1) for p in environ.get("QUERY_STRING", "").split("&") if "=" in p)
        try:
            code, body = self.route(environ.get("REQUEST_METHOD", "GET"), environ.get("PATH_INFO", "/"),
                                    query, environ)
        except Exception:  # noqa: BLE001
            log.exception("unhandled error")
            code, body = 500, {"error": "internal error"}
        data = json.dumps(body).encode()
        start_response(STATUS[code], [("Content-Type", "application/json"), ("Content-Length", str(len(data)))])
        return [data]


def make_app(settings: Settings) -> App:
    return App(settings)
