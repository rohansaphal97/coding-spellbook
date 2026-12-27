"""Boats.

GET   /v1/marinas/{marina_id}/boats              ?page=&per_page=  (old paging, the default)
                                                 ?limit=&cursor=   (keyset paging, newest first)
POST  /v1/marinas/{marina_id}/boats              staff (with owner_id) or owner (for themselves)
GET   /v1/marinas/{marina_id}/boats/{boat_id}
PUT   /v1/marinas/{marina_id}/boats/{boat_id}    replace (kept for owner app 3.x)
PATCH /v1/marinas/{marina_id}/boats/{boat_id}    merge patch with If-Match

`length` and `beam` are deprecated (2026-03-10) in favour of `length_m` and `beam_m`; both are sent
and both are accepted.
"""
from __future__ import annotations

import datetime as dt

from ..auth import authenticate, context, in_marina
from ..concurrency import check_if_match, etag
from ..fields import Fields, ValidationFailed, detail
from ..paging import ListQuery
from ..web import Response, forbidden, not_found
from ..wire import http_date, ts

PER_PAGE = 50
REGISTRATION = r"[A-Z0-9-]{3,12}"
DEPRECATED_ON = dt.date(2026, 3, 10)
SUNSET = DEPRECATED_ON + dt.timedelta(days=184)
DEPRECATION_HEADERS = {"Deprecation": "true", "Sunset": http_date(SUNSET)}
RENAMED = {"length": "length_m", "beam": "beam_m"}   # old name -> new name
LIMITS = {"length_m": (2, 60), "beam_m": (0.5, 20)}


def boat_out(row: dict) -> dict:
    return {"id": row["id"], "owner_id": row["owner_id"], "name": row["name"],
            "length": row["length"], "beam": row["beam"],
            "length_m": row["length"], "beam_m": row["beam"],
            "registration": row["registration"], "created_at": ts(row["created_at"])}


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


def _sizes(body: dict, f: Fields, *, required: bool) -> None:
    """Check length/length_m and beam/beam_m: either name, both only if they agree."""
    for old, new in RENAMED.items():
        low, high = LIMITS[new]
        if old in body and new in body and body[old] != body[new]:
            f.known.update((old, new))
            f.add(new, "conflicting_fields", f"must equal `{old}` when both are sent")
            continue
        name = new if new in body else old
        f.number(name, required=False, minimum=low, maximum=high)
        f.known.update((old, new))
        if name in f.values:
            f.values[old] = f.values.pop(name)
        elif required and old not in body and new not in body and not f.partial:
            f.add(new, "required", "is required")


def _boat_fields(body: dict, principal, *, partial: bool = False, owner: bool = True) -> Fields:
    f = Fields(body, partial=partial)
    f.string("name", max_len=60)
    _sizes(body, f, required=True)
    f.string("registration", max_len=12, pattern=REGISTRATION, upper=True)
    if owner and principal.role == "staff":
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
    rows = req.store.rows("boats", marina_id=marina["id"])
    if principal.role == "owner":
        rows = [r for r in rows if r["owner_id"] == principal.owner_id]
    if "limit" in req.query or "cursor" in req.query:
        q = ListQuery(req)
        items, next_cursor = q.page(rows)
        return Response(200, {"data": [boat_out(r) for r in items], "next_cursor": next_cursor},
                        dict(DEPRECATION_HEADERS))
    problems: list = []
    page = _int_param(req, "page", 1, problems)
    per_page = min(_int_param(req, "per_page", PER_PAGE, problems), 100)
    if problems:
        raise ValidationFailed(problems)
    rows.sort(key=lambda r: r["id"])
    start = (page - 1) * per_page
    return Response(200, {"boats": [boat_out(r) for r in rows[start:start + per_page]],
                          "page": page, "per_page": per_page, "total": len(rows)}, dict(DEPRECATION_HEADERS))


def get_boat(req) -> Response:
    principal, marina = _caller(req, "staff", "owner")
    row = _boat(req, principal, marina)
    return Response(200, boat_out(row), {"ETag": etag(row), **DEPRECATION_HEADERS})


def create_boat(req) -> Response:
    principal, marina = _caller(req, "staff", "owner")
    values = _boat_fields(req.json(), principal).done()
    owner_id = values.pop("owner_id", None) or principal.owner_id
    owner = req.store.get("owners", owner_id)
    if owner is None or owner["marina_id"] != marina["id"]:
        raise ValidationFailed([detail("/owner_id", "not_found", "is not an owner of this marina")])
    row = req.store.insert("boats", {"marina_id": marina["id"], "owner_id": owner_id, **values})
    return Response(201, boat_out(row), dict(DEPRECATION_HEADERS))


def replace_boat(req) -> Response:
    principal, marina = _caller(req, "staff", "owner")
    row = _boat(req, principal, marina)
    body = req.json()
    body.pop("owner_id", None)
    row = req.store.update("boats", row["id"], _boat_fields(body, principal, owner=False).done())
    return Response(200, boat_out(row), dict(DEPRECATION_HEADERS))


def patch_boat(req) -> Response:
    principal, marina = context(req, "staff", "owner")
    row = in_marina(req.store.get("boats", req.params["boat_id"]), marina)
    if row is None or (principal.role == "owner" and row["owner_id"] != principal.owner_id):
        raise not_found("boat")
    body = req.merge_patch()
    check_if_match(req, row)
    values = _boat_fields(body, principal, partial=True, owner=False).done()
    if values:
        row = req.store.update("boats", row["id"], values)
    return Response(200, boat_out(row), {"ETag": etag(row), **DEPRECATION_HEADERS})


def register(router) -> None:
    base = "/v1/marinas/{marina_id}/boats"
    router.add("GET", base, list_boats)
    router.add("POST", base, create_boat)
    router.add("GET", base + "/{boat_id}", get_boat)
    router.add("PUT", base + "/{boat_id}", replace_boat)
    router.add("PATCH", base + "/{boat_id}", patch_boat)
