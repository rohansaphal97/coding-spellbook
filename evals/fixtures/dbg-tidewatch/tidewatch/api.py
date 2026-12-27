"""Request handlers for the readings API. The web layer passes query parameters as a dict of
strings and turns the returned dict into JSON."""

from __future__ import annotations

import base64
from datetime import datetime
from typing import Optional

from . import parse
from .store import ReadingStore
from .summary import summarize

DEFAULT_LIMIT = 100
MAX_LIMIT = 500


class BadRequest(ValueError):
    pass


def _encode_cursor(key) -> str:
    ts, seq = key
    raw = f"{ts.isoformat()}|{seq}".encode("utf-8")
    return base64.urlsafe_b64encode(raw).decode("ascii")


def _decode_cursor(token: str):
    try:
        raw = base64.urlsafe_b64decode(token.encode("ascii")).decode("utf-8")
        ts_text, seq_text = raw.rsplit("|", 1)
        return (datetime.fromisoformat(ts_text), int(seq_text))
    except (ValueError, UnicodeError) as exc:
        raise BadRequest("bad cursor") from exc


def _limit(params: dict) -> int:
    try:
        limit = int(params.get("limit", DEFAULT_LIMIT))
    except ValueError as exc:
        raise BadRequest("limit must be a number") from exc
    if limit <= 0:
        raise BadRequest("limit must be positive")
    return min(limit, MAX_LIMIT)


def reading_to_dict(r: parse.Reading) -> dict:
    return {"station": r.station_name, "ts": r.ts.isoformat().replace("+00:00", "Z"),
            "metric": r.metric, "value": r.value, "unit": r.unit}


def list_readings(store: ReadingStore, params: dict) -> dict:
    """GET /readings?limit=&cursor=&station= -> {"items": [...], "next_cursor": str | None}"""
    limit = _limit(params)
    token: Optional[str] = params.get("cursor") or None
    after = _decode_cursor(token) if token else None
    rows, next_key = store.page(limit, after=after, station=params.get("station") or None)
    return {"items": [reading_to_dict(r) for r in rows],
            "next_cursor": _encode_cursor(next_key) if next_key is not None else None}


def post_reading(store: ReadingStore, body: dict) -> dict:
    """POST /readings with {"station", "ts", "value", "unit"}."""
    try:
        reading = parse.make_reading(body["station"], body["ts"], body["value"], body["unit"])
    except KeyError as exc:
        raise BadRequest(f"missing field {exc.args[0]}") from exc
    except parse.ParseError as exc:
        raise BadRequest(str(exc)) from exc
    store.add(reading)
    return reading_to_dict(reading)


def station_readings(store: ReadingStore, station: str, metric: Optional[str] = None) -> list[dict]:
    """GET /stations/<name>/readings"""
    return [reading_to_dict(r) for r in store.query(station=station, metric=metric)]


def station_summary(store: ReadingStore, params: dict) -> list[dict]:
    """GET /summary?metric=water_level"""
    metric = params.get("metric") or None
    return summarize(store.query(metric=metric))
