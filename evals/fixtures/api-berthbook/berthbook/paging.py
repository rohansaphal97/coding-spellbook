"""List queries (docs/api-guidelines.rst rule 17): limit, cursor, unknown parameters, keyset pages.

    q = ListQuery(req, filters=("status",))
    rows = [...]                                   # already filtered with q.filters
    items, next_cursor = q.page(rows)              # newest first by (created_at, id)

ListQuery covers the default order only. An endpoint with a `sort` parameter must also put the sort
into the cursor and compare the right key.
"""
from __future__ import annotations

import base64
import binascii
import json

from .fields import ValidationFailed, detail
from .wire import ts

DEFAULT_LIMIT = 25
MAX_LIMIT = 100


def encode_cursor(data: dict) -> str:
    raw = json.dumps(data, sort_keys=True, separators=(",", ":")).encode()
    return base64.urlsafe_b64encode(raw).decode().rstrip("=")


def decode_cursor(token: str) -> dict | None:
    try:
        raw = base64.urlsafe_b64decode(token + "=" * (-len(token) % 4))
        data = json.loads(raw)
    except (ValueError, binascii.Error, UnicodeDecodeError):
        return None
    return data if isinstance(data, dict) else None


def default_key(row: dict) -> list:
    return [ts(row["created_at"]), row["id"]]


class ListQuery:
    def __init__(self, req, *, filters: tuple[str, ...] = (), default_limit: int = DEFAULT_LIMIT) -> None:
        problems: list[dict] = []
        allowed = {"limit", "cursor", *filters}
        for name in req.query:
            if name not in allowed:
                problems.append(detail(name, "unknown_parameter", "is not a known parameter", "query"))
        self.filters = {name: req.query[name] for name in filters if name in req.query}
        self.limit = default_limit
        raw_limit = req.query.get("limit")
        if raw_limit is not None:
            if not raw_limit.isdigit():
                problems.append(detail("limit", "wrong_type", "must be an integer", "query"))
            elif not 1 <= int(raw_limit) <= MAX_LIMIT:
                problems.append(detail("limit", "out_of_range", f"must be from 1 to {MAX_LIMIT}", "query"))
            else:
                self.limit = int(raw_limit)
        self.after = None
        raw_cursor = req.query.get("cursor")
        if raw_cursor is not None:
            data = decode_cursor(raw_cursor)
            if data is None or not isinstance(data.get("k"), list):
                problems.append(detail("cursor", "invalid_format", "is not a cursor from this API", "query"))
            elif data.get("f") != self.filters:
                problems.append(detail("cursor", "cursor_mismatch",
                                       "was made for other filters", "query"))
            else:
                self.after = data["k"]
        self.problems = problems
        if problems:
            raise ValidationFailed(problems)

    def page(self, rows: list[dict], key=default_key) -> tuple[list[dict], str | None]:
        ordered = sorted(rows, key=key, reverse=True)
        if self.after is not None:
            ordered = [r for r in ordered if key(r) < self.after]
        items = ordered[: self.limit]
        more = len(ordered) > self.limit
        next_cursor = encode_cursor({"k": key(items[-1]), "f": self.filters}) if more else None
        return items, next_cursor
