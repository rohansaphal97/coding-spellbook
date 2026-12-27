"""How the client libraries reach the API. Tests use the in-process transports below."""
from __future__ import annotations

import json


class TransportTimeout(Exception):
    """No answer arrived in time. The server may or may not have handled the request."""


class InProcessTransport:
    def __init__(self, app) -> None:
        self.app = app
        self.sent: list[tuple[str, str, dict]] = []

    def send(self, method: str, path: str, query: dict | None = None, body: dict | None = None,
             headers: dict | None = None):
        raw = None if body is None else json.dumps(body).encode()
        self.sent.append((method, path, dict(headers or {})))
        return self.app.handle(method, path, query or {}, raw, headers or {})


class FlakyTransport:
    """Like the marina's mobile uplink: for the request numbers in `lose` (1-based), the server
    handles the request, but the answer is lost on the way back and the caller gets a timeout."""

    def __init__(self, inner, lose=()) -> None:
        self.inner = inner
        self.lose = set(lose)
        self.count = 0

    def send(self, method, path, query=None, body=None, headers=None):
        self.count += 1
        result = self.inner.send(method, path, query, body, headers)
        if self.count in self.lose:
            raise TransportTimeout(f"{method} {path}")
        return result
