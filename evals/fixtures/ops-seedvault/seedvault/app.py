"""The WSGI application."""

from __future__ import annotations

import json
import logging
import re
import sqlite3
from typing import Callable, Iterable

from .catalog import Catalog
from .config import Settings

log = logging.getLogger("seedvault")
STATUS = {200: "200 OK", 404: "404 Not Found", 405: "405 Method Not Allowed", 409: "409 Conflict",
          500: "500 Internal Server Error", 503: "503 Service Unavailable"}
ONE = re.compile(r"^/varieties/(\d+)$")
TAKE = re.compile(r"^/varieties/(\d+)/take$")


class SeedApp:
    def __init__(self, settings: Settings, catalog: Catalog | None = None):
        self.catalog = catalog or Catalog(settings.db_path)

    def route(self, method: str, path: str, query: dict) -> tuple[int, dict | list]:
        if path == "/healthz":
            try:
                self.catalog.ping()
            except sqlite3.Error:
                return 503, {"status": "unavailable"}
            return 200, {"status": "ok"}
        if path == "/varieties" and method == "GET":
            return 200, self.catalog.list_varieties(query.get("crop"))
        m = ONE.match(path)
        if m and method == "GET":
            row = self.catalog.get(int(m.group(1)))
            return (200, row) if row else (404, {"error": "no such variety"})
        m = TAKE.match(path)
        if m and method == "POST":
            try:
                return 200, {"packets": self.catalog.take_packet(int(m.group(1)))}
            except ValueError as exc:
                return 409, {"error": str(exc)}
        if path.startswith("/varieties"):
            return 405, {"error": "method not allowed"}
        return 404, {"error": "not found"}

    def __call__(self, environ: dict, start_response: Callable) -> Iterable[bytes]:
        query = dict(p.split("=", 1) for p in environ.get("QUERY_STRING", "").split("&") if "=" in p)
        try:
            code, body = self.route(environ.get("REQUEST_METHOD", "GET"), environ.get("PATH_INFO", "/"), query)
        except Exception:  # noqa: BLE001
            log.exception("unhandled error")
            code, body = 500, {"error": "internal error"}
        data = json.dumps(body).encode()
        start_response(STATUS[code], [("Content-Type", "application/json"), ("Content-Length", str(len(data)))])
        return [data]
