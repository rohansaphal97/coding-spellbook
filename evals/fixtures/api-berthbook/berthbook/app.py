"""The application object: `App(store).handle(method, path, query, body, headers)`."""
from __future__ import annotations

import itertools
import json
import logging

from .routes import build_router
from .web import ApiError, Request, Response

log = logging.getLogger("berthbook")


class App:
    def __init__(self, store) -> None:
        self.store = store
        self.router = build_router()
        self._request_numbers = itertools.count(1)

    def handle(self, method: str, path: str, query: dict | None = None, body: bytes | None = None,
               headers: dict | None = None) -> tuple[int, dict, dict | None]:
        """Answer one request. Returns (status, headers, body); body is a dict or None."""
        req = Request(method, path, query, headers, body, self.store)
        req.request_id = req.header("X-Request-Id") or f"req_{next(self._request_numbers):06d}"
        try:
            handler, params = self.router.match(req.method, path)
            req.params = params
            resp = handler(req)
            # Everything we send must be plain JSON (no dates, no NaN).
            resp_body = None if resp.body is None else json.loads(json.dumps(resp.body, allow_nan=False))
            resp = Response(resp.status, resp_body, resp.headers)
        except ApiError as exc:
            resp = Response(exc.status, exc.body(req.request_id), dict(exc.headers))
        except Exception:  # noqa: BLE001 - one bad handler must not take the server down
            log.exception("unhandled error in %s %s", method, path)
            err = ApiError(500, "internal_error", "Something went wrong on our side.")
            resp = Response(500, err.body(req.request_id))
        out_headers = {"X-Request-Id": req.request_id, **resp.headers}
        if resp.body is not None:
            out_headers.setdefault("Content-Type", "application/json")
        return resp.status, out_headers, resp.body
