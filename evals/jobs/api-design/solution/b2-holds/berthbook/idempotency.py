"""Idempotency-Key handling (docs/api-guidelines.rst rule 16).

    router.add("POST", path, idempotent(create_thing))
"""
from __future__ import annotations

import datetime as dt
import json
import re

from .auth import authenticate
from .web import ApiError, Response

KEY_RE = re.compile(r"[!-~]{1,64}")
KEEP = dt.timedelta(hours=24)
REPLAYED_HEADERS = ("Location", "ETag")


def _records(store) -> dict:
    if not hasattr(store, "idempotency_records"):
        store.idempotency_records = {}
    return store.idempotency_records


def _fingerprint(req):
    if not req.has_body():
        return None
    try:
        return json.dumps(json.loads(req.raw.decode("utf-8")), sort_keys=True)
    except (ValueError, UnicodeDecodeError):
        return ("raw", req.raw)


def idempotent(handler):
    def wrapped(req) -> Response:
        key = req.header("Idempotency-Key")
        if key is None:
            return handler(req)
        principal = authenticate(req)
        if not KEY_RE.fullmatch(key):
            raise ApiError(400, "invalid_idempotency_key",
                           "Idempotency-Key must be 1 to 64 printable ASCII characters without spaces.")
        records = _records(req.store)
        scope = (principal.key, req.method, req.path, key)
        now = req.store.now()
        fingerprint = _fingerprint(req)
        record = records.get(scope)
        if record is not None and now - record["at"] < KEEP:
            if record["fingerprint"] != fingerprint:
                raise ApiError(422, "idempotency_key_reused",
                               "This Idempotency-Key was used for a different request.")
            return Response(record["status"], record["body"], {**record["headers"], "Idempotent-Replayed": "true"})
        try:
            resp = handler(req)
        except ApiError as exc:
            if exc.status == 409:
                records[scope] = {"at": now, "fingerprint": fingerprint, "status": exc.status,
                                  "body": exc.body(req.request_id), "headers": {}}
            raise
        if 200 <= resp.status < 300:
            headers = {k: v for k, v in resp.headers.items() if k in REPLAYED_HEADERS}
            records[scope] = {"at": now, "fingerprint": fingerprint, "status": resp.status,
                              "body": json.loads(json.dumps(resp.body)), "headers": headers}
        return resp
    return wrapped
