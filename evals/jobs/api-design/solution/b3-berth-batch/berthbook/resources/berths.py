"""Berths: the reference implementation of docs/api-guidelines.rst.

GET    /v1/marinas/{marina_id}/berths                 list (all roles)
POST   /v1/marinas/{marina_id}/berths                 create (staff)
GET    /v1/marinas/{marina_id}/berths/{berth_id}      read (all roles)
PATCH  /v1/marinas/{marina_id}/berths/{berth_id}      update (staff)
DELETE /v1/marinas/{marina_id}/berths/{berth_id}      delete (staff)
POST   /v1/marinas/{marina_id}/berths/batch           create up to 100 berths (staff)
"""
from __future__ import annotations

from ..auth import context, in_marina
from ..concurrency import check_if_match, etag
from ..fields import Fields, ValidationFailed, detail
from ..paging import ListQuery
from ..web import ApiError, Response, conflict, not_found
from ..wire import ts

STATUSES = ("active", "closed")
CODE_PATTERN = r"[A-Z]-\d{1,3}"


def berth_fields(body: dict, *, partial: bool = False, prefix: str = "") -> Fields:
    """The checks for a berth body. Call .done() (raises) or .check() (returns problems)."""
    f = Fields(body, partial=partial, prefix=prefix)
    f.string("code", max_len=8, pattern=CODE_PATTERN, upper=True)
    f.number("length_m", minimum=2, maximum=100)
    f.number("width_m", minimum=1, maximum=30)
    f.boolean("has_power", required=False)
    f.money("nightly_rate")
    f.enum("status", STATUSES, required=False)
    return f


def berth_out(row: dict) -> dict:
    return {
        "id": row["id"], "marina_id": row["marina_id"], "code": row["code"],
        "length_m": row["length_m"], "width_m": row["width_m"], "has_power": row["has_power"],
        "nightly_rate": dict(row["nightly_rate"]), "status": row["status"],
        "created_at": ts(row["created_at"]), "updated_at": ts(row["updated_at"]),
    }


def berth_path(row: dict) -> str:
    return f"/v1/marinas/{row['marina_id']}/berths/{row['id']}"


def code_taken(store, marina_id: str, code: str, except_id: str | None = None) -> bool:
    return any(r["id"] != except_id for r in store.rows("berths", marina_id=marina_id, code=code))


def find_berth(req, marina: dict) -> dict:
    row = in_marina(req.store.get("berths", req.params["berth_id"]), marina)
    if row is None:
        raise not_found("berth")
    return row


def create_berth_row(store, marina: dict, values: dict) -> dict:
    """Store a validated berth. 409 code_taken if the code is in use in this marina."""
    if code_taken(store, marina["id"], values["code"]):
        raise conflict("code_taken", f"Berth code {values['code']} is already in use.")
    return store.insert("berths", {"marina_id": marina["id"], "has_power": False, "status": "active", **values})


# -- handlers --------------------------------------------------------------------------------

def list_berths(req) -> Response:
    _, marina = context(req, "staff", "owner", "partner")
    q = ListQuery(req, filters=("status", "has_power"))
    problems = []
    statuses = q.filters.get("status", "").split(",") if "status" in q.filters else None
    if statuses is not None and any(s not in STATUSES for s in statuses):
        problems.append(detail("status", "not_in_enum", f"must be any of: {', '.join(STATUSES)}", "query"))
    power = q.filters.get("has_power")
    if power is not None and power not in ("true", "false"):
        problems.append(detail("has_power", "not_in_enum", "must be true or false", "query"))
    if problems:
        raise ValidationFailed(problems)
    rows = [r for r in req.store.rows("berths", marina_id=marina["id"])
            if (statuses is None or r["status"] in statuses)
            and (power is None or r["has_power"] == (power == "true"))]
    items, next_cursor = q.page(rows)
    return Response(200, {"data": [berth_out(r) for r in items], "next_cursor": next_cursor})


def get_berth(req) -> Response:
    _, marina = context(req, "staff", "owner", "partner")
    row = find_berth(req, marina)
    return Response(200, berth_out(row), {"ETag": etag(row)})


def create_berth(req) -> Response:
    _, marina = context(req, "staff")
    values = berth_fields(req.json()).done()
    row = create_berth_row(req.store, marina, values)
    return Response(201, berth_out(row), {"Location": berth_path(row), "ETag": etag(row)})


def patch_berth(req) -> Response:
    _, marina = context(req, "staff")
    row = find_berth(req, marina)
    body = req.merge_patch()
    check_if_match(req, row)
    values = berth_fields(body, partial=True).done()
    if "code" in values and code_taken(req.store, marina["id"], values["code"], except_id=row["id"]):
        raise conflict("code_taken", f"Berth code {values['code']} is already in use.")
    if values:
        row = req.store.update("berths", row["id"], values)
    return Response(200, berth_out(row), {"ETag": etag(row)})


def delete_berth(req) -> Response:
    _, marina = context(req, "staff")
    row = find_berth(req, marina)
    check_if_match(req, row)
    req.store.delete("berths", row["id"])
    return Response(204)


MAX_BATCH = 100


def batch_create_berths(req) -> Response:
    _, marina = context(req, "staff")
    body = req.json()
    top = Fields(body)
    top.known.add("items")
    items = body.get("items")
    if "items" not in body:
        top.add("items", "required", "is required")
    elif not isinstance(items, list):
        top.add("items", "wrong_type", "must be an array")
    elif not 1 <= len(items) <= MAX_BATCH:
        top.add("items", "out_of_range", f"must hold 1 to {MAX_BATCH} items")
    top.done()
    results, codes_seen = [], set()
    for index, item in enumerate(items):
        prefix = f"/items/{index}"
        if not isinstance(item, dict):
            problems = [detail(prefix, "wrong_type", "must be an object")]
        else:
            f = berth_fields(item, prefix=prefix)
            problems = f.check()
            code = f.values.get("code")
            if not problems and code in codes_seen:
                problems = [detail(f"{prefix}/code", "duplicate", "repeats the code of an earlier item")]
        if problems:
            error = ValidationFailed(problems)
            results.append({"index": index, "status": 422, "error": _item_error(error)})
            continue
        codes_seen.add(f.values["code"])
        try:
            row = create_berth_row(req.store, marina, f.values)
        except ApiError as exc:
            results.append({"index": index, "status": exc.status, "error": _item_error(exc)})
            continue
        results.append({"index": index, "status": 201, "data": berth_out(row)})
    return Response(200, {"results": results})


def _item_error(exc: ApiError) -> dict:
    out = {"code": exc.code, "message": exc.message}
    if exc.details is not None:
        out["details"] = exc.details
    return out


def register(router) -> None:
    base = "/v1/marinas/{marina_id}/berths"
    router.add("GET", base, list_berths)
    router.add("POST", base, create_berth)
    router.add("POST", base + "/batch", batch_create_berths)
    router.add("GET", base + "/{berth_id}", get_berth)
    router.add("PATCH", base + "/{berth_id}", patch_berth)
    router.add("DELETE", base + "/{berth_id}", delete_berth)
