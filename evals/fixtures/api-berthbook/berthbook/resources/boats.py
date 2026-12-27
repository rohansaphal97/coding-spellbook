"""Boats.

GET  /v1/marinas/{marina_id}/boats              ?page=&per_page=   staff: all boats; owner: own boats
POST /v1/marinas/{marina_id}/boats              staff (with owner_id) or owner (for themselves)
GET  /v1/marinas/{marina_id}/boats/{boat_id}
PUT  /v1/marinas/{marina_id}/boats/{boat_id}    replace name, length, beam, registration
"""
from __future__ import annotations

from ..auth import authenticate
from ..fields import Fields, ValidationFailed, detail
from ..web import Response, forbidden, not_found
from ..wire import ts

PER_PAGE = 50
REGISTRATION = r"[A-Z0-9-]{3,12}"


def boat_out(row: dict) -> dict:
    return {"id": row["id"], "owner_id": row["owner_id"], "name": row["name"], "length": row["length"],
            "beam": row["beam"], "registration": row["registration"], "created_at": ts(row["created_at"])}


def _caller(req, *roles):
    principal = authenticate(req)
    marina = req.store.get("marinas", req.params["marina_id"])
    if marina is None:
        raise not_found("marina")
    if principal.marina_id != marina["id"] or principal.role not in roles:
        raise forbidden()
    return principal, marina


def _boat(req, principal, marina) -> dict:
    row = req.store.get("boats", req.params["boat_id"])
    if row is None:
        raise not_found("boat")
    if row["marina_id"] != marina["id"]:
        raise forbidden()
    if principal.role == "owner" and row["owner_id"] != principal.owner_id:
        raise forbidden()
    return row


def _boat_fields(body: dict, principal) -> Fields:
    f = Fields(body)
    f.string("name", max_len=60)
    f.number("length", minimum=2, maximum=60)
    f.number("beam", minimum=0.5, maximum=20)
    f.string("registration", max_len=12, pattern=REGISTRATION, upper=True)
    if principal.role == "staff":
        f.string("owner_id", max_len=20)
    return f


def _int_param(req, name: str, default: int, problems: list) -> int:
    raw = req.query.get(name)
    if raw is None:
        return default
    if not raw.isdigit() or int(raw) < 1:
        problems.append(detail(name, "wrong_type", "must be a positive integer", "query"))
        return default
    return int(raw)


def list_boats(req) -> Response:
    principal, marina = _caller(req, "staff", "owner")
    problems: list = []
    page = _int_param(req, "page", 1, problems)
    per_page = min(_int_param(req, "per_page", PER_PAGE, problems), 100)
    if problems:
        raise ValidationFailed(problems)
    rows = req.store.rows("boats", marina_id=marina["id"])
    if principal.role == "owner":
        rows = [r for r in rows if r["owner_id"] == principal.owner_id]
    rows.sort(key=lambda r: r["id"])
    start = (page - 1) * per_page
    return Response(200, {"boats": [boat_out(r) for r in rows[start:start + per_page]],
                          "page": page, "per_page": per_page, "total": len(rows)})


def get_boat(req) -> Response:
    principal, marina = _caller(req, "staff", "owner")
    return Response(200, boat_out(_boat(req, principal, marina)))


def create_boat(req) -> Response:
    principal, marina = _caller(req, "staff", "owner")
    f = _boat_fields(req.json(), principal)
    values = f.done()
    owner_id = values.pop("owner_id", None) or principal.owner_id
    owner = req.store.get("owners", owner_id)
    if owner is None or owner["marina_id"] != marina["id"]:
        raise ValidationFailed([detail("/owner_id", "not_found", "is not an owner of this marina")])
    row = req.store.insert("boats", {"marina_id": marina["id"], "owner_id": owner_id, **values})
    return Response(201, boat_out(row))


def replace_boat(req) -> Response:
    principal, marina = _caller(req, "staff", "owner")
    row = _boat(req, principal, marina)
    body = req.json()
    body.pop("owner_id", None)
    f = Fields(body)
    f.string("name", max_len=60)
    f.number("length", minimum=2, maximum=60)
    f.number("beam", minimum=0.5, maximum=20)
    f.string("registration", max_len=12, pattern=REGISTRATION, upper=True)
    row = req.store.update("boats", row["id"], f.done())
    return Response(200, boat_out(row))


def register(router) -> None:
    base = "/v1/marinas/{marina_id}/boats"
    router.add("GET", base, list_boats)
    router.add("POST", base, create_boat)
    router.add("GET", base + "/{boat_id}", get_boat)
    router.add("PUT", base + "/{boat_id}", replace_boat)
