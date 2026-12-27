"""Bookings.

GET  /v1/marinas/{marina_id}/bookings                          staff: all; owner: own boats; partner: own
POST /v1/marinas/{marina_id}/bookings                          staff, owner, partner
GET  /v1/marinas/{marina_id}/bookings/{booking_id}
POST /v1/marinas/{marina_id}/bookings/{booking_id}/check-in    staff
POST /v1/marinas/{marina_id}/bookings/{booking_id}/cancel      staff: any; owner: own boats; partner: own
"""
from __future__ import annotations

from ..auth import authenticate, context, in_marina
from ..concurrency import check_if_match, etag
from ..fields import Fields
from ..idempotency import idempotent
from ..web import Response, conflict, forbidden, not_found
from ..wire import day, money, ts

MAX_NIGHTS = 28
LIVE = ("confirmed", "checked_in")


def booking_out(row: dict) -> dict:
    return {
        "id": row["id"], "marina_id": row["marina_id"], "berth_id": row["berth_id"],
        "boat_id": row["boat_id"], "arrival": day(row["arrival"]), "departure": day(row["departure"]),
        "nights": (row["departure"] - row["arrival"]).days, "status": row["status"],
        "price": money(row["price_minor"]), "created_by": row["created_by"],
        "created_at": row["created_at"].isoformat(),
        "checked_in_at": row["checked_in_at"].isoformat() if row.get("checked_in_at") else None,
        "cancelled_at": ts(row.get("cancelled_at")),
        "cancel_reason": row.get("cancel_reason"),
        "refund": money(row["refund_minor"]) if row.get("refund_minor") is not None else None,
    }


def refund_minor(price_minor: int, days_before: int) -> int:
    """The cancellation policy in docs/api.rst, rounded down to a whole cent."""
    if days_before >= 14:
        return price_minor
    if days_before >= 2:
        return price_minor // 2
    return 0


def _caller(req, *roles):
    principal = authenticate(req)
    marina = req.store.get("marinas", req.params["marina_id"])
    if marina is None:
        raise not_found("marina")
    if principal.marina_id != marina["id"] or principal.role not in roles:
        raise forbidden()
    return principal, marina


def visible(store, principal, row: dict) -> bool:
    if principal.role == "staff":
        return True
    if principal.role == "partner":
        return row["created_by"] == principal.partner_id
    boat = store.get("boats", row["boat_id"]) if row["boat_id"] else None
    return boat is not None and boat["owner_id"] == principal.owner_id


def _booking(req, principal, marina) -> dict:
    row = req.store.get("bookings", req.params["booking_id"])
    if row is None:
        raise not_found("booking")
    if row["marina_id"] != marina["id"] or not visible(req.store, principal, row):
        raise forbidden()
    return row


def overlaps(store, berth_id: str, arrival, departure, except_id: str | None = None) -> bool:
    for other in store.rows("bookings", berth_id=berth_id):
        if other["id"] == except_id or other["status"] not in LIVE:
            continue
        if arrival < other["departure"] and other["arrival"] < departure:
            return True
    return False


def list_bookings(req) -> Response:
    principal, marina = _caller(req, "staff", "owner", "partner")
    rows = [r for r in req.store.rows("bookings", marina_id=marina["id"]) if visible(req.store, principal, r)]
    rows.sort(key=lambda r: r["id"])
    return Response(200, {"bookings": [booking_out(r) for r in rows]})


def get_booking(req) -> Response:
    principal, marina = _caller(req, "staff", "owner", "partner")
    row = _booking(req, principal, marina)
    return Response(200, booking_out(row), {"ETag": etag(row)})


def cancel(req) -> Response:
    principal, marina = context(req, "staff", "owner", "partner")
    row = in_marina(req.store.get("bookings", req.params["booking_id"]), marina)
    if row is None or not visible(req.store, principal, row):
        raise not_found("booking")
    body = req.json() if req.has_body() else {}
    check_if_match(req, row)
    f = Fields(body)
    f.string("reason", required=False, nullable=True, max_len=200)
    values = f.done()
    if row["status"] != "confirmed":
        raise conflict("invalid_state", f"Only a confirmed booking can be cancelled; this one is {row['status']}.")
    days_before = (row["arrival"] - req.store.today()).days
    row = req.store.update("bookings", row["id"], {
        "status": "cancelled", "cancelled_at": req.store.now(), "cancel_reason": values.get("reason"),
        "refund_minor": refund_minor(row["price_minor"], days_before)})
    return Response(200, booking_out(row), {"ETag": etag(row)})


def create_booking(req) -> Response:
    principal, marina = _caller(req, "staff", "owner", "partner")
    key = req.header("Idempotency-Key")
    if key and key in req.store.legacy_booking_keys:
        return Response(201, req.store.legacy_booking_keys[key])
    body = req.json()
    today = req.store.today()
    f = Fields(body)
    f.string("berth_id", max_len=20)
    f.string("boat_id", max_len=20, required=principal.role != "partner")
    f.date("arrival", earliest=today)
    f.date("departure")
    values = f.done()
    berth = req.store.get("berths", values["berth_id"])
    if berth is None or berth["marina_id"] != marina["id"]:
        raise not_found("berth")
    boat_id = values.get("boat_id")
    if boat_id:
        boat = req.store.get("boats", boat_id)
        if boat is None or boat["marina_id"] != marina["id"]:
            raise not_found("boat")
        if principal.role == "owner" and boat["owner_id"] != principal.owner_id:
            raise forbidden()
    nights = (values["departure"] - values["arrival"]).days
    if not 1 <= nights <= MAX_NIGHTS:
        raise conflict("invalid_stay", f"A stay is 1 to {MAX_NIGHTS} nights.")
    if berth["status"] != "active" or overlaps(req.store, berth["id"], values["arrival"], values["departure"]):
        raise conflict("berth_unavailable", "The berth is not free for these dates.")
    row = req.store.insert("bookings", {
        "marina_id": marina["id"], "berth_id": berth["id"], "boat_id": boat_id,
        "arrival": values["arrival"], "departure": values["departure"],
        "price_minor": nights * berth["nightly_rate"]["amount_minor"], "status": "confirmed",
        "created_by": principal.partner_id if principal.role == "partner" else None,
    })
    out = booking_out(row)
    if key:
        req.store.legacy_booking_keys[key] = out
    return Response(201, out)


def check_in(req) -> Response:
    principal, marina = _caller(req, "staff")
    row = _booking(req, principal, marina)
    if row["status"] != "confirmed":
        raise conflict("invalid_state", f"The booking is {row['status']}.")
    row = req.store.update("bookings", row["id"], {"status": "checked_in", "checked_in_at": req.store.now()})
    return Response(200, booking_out(row))


def register(router) -> None:
    base = "/v1/marinas/{marina_id}/bookings"
    router.add("GET", base, list_bookings)
    router.add("POST", base, create_booking)
    router.add("GET", base + "/{booking_id}", get_booking)
    router.add("POST", base + "/{booking_id}/check-in", check_in)
    router.add("POST", base + "/{booking_id}/cancel", idempotent(cancel))
