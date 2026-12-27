"""Holds: a partner keeps a berth free for 30 minutes while its customer pays.

POST /v1/marinas/{marina_id}/holds              staff, partner (honours Idempotency-Key)
GET  /v1/marinas/{marina_id}/holds/{hold_id}    staff: any; partner: own holds
"""
from __future__ import annotations

import datetime as dt

from ..auth import context, in_marina
from ..concurrency import etag
from ..fields import Fields, ValidationFailed
from ..idempotency import idempotent
from ..web import Response, conflict, not_found
from ..wire import day, money, ts
from .bookings import MAX_NIGHTS, overlaps

HOLD_FOR = dt.timedelta(minutes=30)


def hold_out(row: dict) -> dict:
    return {"id": row["id"], "marina_id": row["marina_id"], "berth_id": row["berth_id"],
            "arrival": day(row["arrival"]), "departure": day(row["departure"]),
            "nights": (row["departure"] - row["arrival"]).days, "boat_length_m": row["boat_length_m"],
            "price": money(row["price_minor"]), "created_by": row["created_by"],
            "expires_at": ts(row["expires_at"]), "created_at": ts(row["created_at"])}


def hold_path(row: dict) -> str:
    return f"/v1/marinas/{row['marina_id']}/holds/{row['id']}"


def hold_blocks(store, berth_id: str, arrival, departure) -> bool:
    now = store.now()
    return any(h["expires_at"] > now and arrival < h["departure"] and h["arrival"] < departure
               for h in store.rows("holds", berth_id=berth_id))


def create_hold(req) -> Response:
    principal, marina = context(req, "staff", "partner")
    body = req.json()
    today = req.store.today()
    f = Fields(body)
    f.string("berth_id", max_len=20)
    f.date("arrival", earliest=today)
    f.date("departure")
    f.number("boat_length_m", minimum=1, maximum=100)
    f.check()
    v = f.values
    berth = None
    if "berth_id" in v:
        berth = in_marina(req.store.get("berths", v["berth_id"]), marina)
        if berth is None:
            f.add("berth_id", "not_found", "is not a berth of this marina")
    if "arrival" in v and "departure" in v:
        nights = (v["departure"] - v["arrival"]).days
        if not 1 <= nights <= MAX_NIGHTS:
            f.add("departure", "out_of_range", f"must be 1 to {MAX_NIGHTS} nights after arrival")
    if berth is not None and "boat_length_m" in v and v["boat_length_m"] > berth["length_m"]:
        f.add("boat_length_m", "out_of_range", f"must be at most the berth length {berth['length_m']}")
    if f.problems:
        raise ValidationFailed(f.problems)
    if (berth["status"] != "active" or overlaps(req.store, berth["id"], v["arrival"], v["departure"])
            or hold_blocks(req.store, berth["id"], v["arrival"], v["departure"])):
        raise conflict("berth_unavailable", "The berth is not free for these dates.")
    nights = (v["departure"] - v["arrival"]).days
    row = req.store.insert("holds", {
        "marina_id": marina["id"], "berth_id": berth["id"], "arrival": v["arrival"],
        "departure": v["departure"], "boat_length_m": v["boat_length_m"],
        "price_minor": nights * berth["nightly_rate"]["amount_minor"],
        "created_by": principal.partner_id, "expires_at": req.store.now() + HOLD_FOR,
    }, prefix="hld")
    return Response(201, hold_out(row), {"Location": hold_path(row), "ETag": etag(row)})


def get_hold(req) -> Response:
    principal, marina = context(req, "staff", "partner")
    row = in_marina(req.store.get("holds", req.params["hold_id"]), marina)
    if row is None or (principal.role == "partner" and row["created_by"] != principal.partner_id):
        raise not_found("hold")
    return Response(200, hold_out(row), {"ETag": etag(row)})


def register(router) -> None:
    router.add("POST", "/v1/marinas/{marina_id}/holds", idempotent(create_hold))
    router.add("GET", "/v1/marinas/{marina_id}/holds/{hold_id}", get_hold)
