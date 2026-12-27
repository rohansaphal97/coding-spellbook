"""Invoices.

GET /v1/marinas/{marina_id}/invoices                staff: all; owner: own invoices
    ?status=open,overdue  ?owner_id=  ?issued_at_from=  ?issued_at_to=  ?due_on_from=  ?due_on_to=
    ?sort=issued_at|-issued_at|due_on|-due_on|total|-total  ?limit=  ?cursor=
GET /v1/marinas/{marina_id}/invoices/{invoice_id}   staff: any; owner: own invoices
"""
from __future__ import annotations

import datetime as dt

from ..auth import authenticate, context
from ..concurrency import etag
from ..fields import ValidationFailed, detail, parse_date
from ..paging import ListQuery, encode_cursor
from ..web import Response, forbidden, not_found
from ..wire import day, money, ts

STATUSES = ("open", "paid", "overdue", "void")
SORTS = {
    "created_at": lambda r: ts(r["created_at"]),
    "issued_at": lambda r: ts(r["issued_at"]),
    "due_on": lambda r: day(r["due_on"]),
    "total": lambda r: r["total_minor"],
}
FILTERS = ("status", "owner_id", "issued_at_from", "issued_at_to", "due_on_from", "due_on_to", "sort")


def invoice_out(row: dict) -> dict:
    return {
        "id": row["id"], "marina_id": row["marina_id"], "owner_id": row["owner_id"],
        "booking_id": row["booking_id"], "status": row["status"], "issued_at": ts(row["issued_at"]),
        "due_on": day(row["due_on"]), "total": money(row["total_minor"]),
        "total_eur": row["total_minor"] / 100,
    }


def _day_start(value: dt.date) -> dt.datetime:
    return dt.datetime(value.year, value.month, value.day, tzinfo=dt.timezone.utc)


def list_invoices(req) -> Response:
    principal, marina = context(req, "staff", "owner")
    q = ListQuery(req, filters=FILTERS)
    f = q.filters
    problems = []
    statuses = f["status"].split(",") if "status" in f else None
    if statuses is not None and any(s not in STATUSES for s in statuses):
        problems.append(detail("status", "not_in_enum", f"must be any of: {', '.join(STATUSES)}", "query"))
    bounds = {}
    for name in ("issued_at_from", "issued_at_to", "due_on_from", "due_on_to"):
        if name in f:
            parsed = parse_date(f[name])
            if parsed is None:
                problems.append(detail(name, "invalid_format", "must be a date YYYY-MM-DD", "query"))
            else:
                bounds[name] = _day_start(parsed) if name.startswith("issued") else parsed
    sort = f.get("sort", "-created_at")
    descending = sort.startswith("-")
    field = sort.lstrip("-")
    if field not in SORTS or field == "created_at" and "sort" in f:
        problems.append(detail("sort", "not_in_enum",
                               "must be one of: issued_at, due_on, total (with - for descending)", "query"))
    if problems:
        raise ValidationFailed(problems)

    rows = req.store.rows("invoices", marina_id=marina["id"])
    if principal.role == "owner":
        rows = [r for r in rows if r["owner_id"] == principal.owner_id]
    rows = [r for r in rows
            if (statuses is None or r["status"] in statuses)
            and ("owner_id" not in f or r["owner_id"] == f["owner_id"])
            and ("issued_at_from" not in bounds or r["issued_at"] >= bounds["issued_at_from"])
            and ("issued_at_to" not in bounds or r["issued_at"] < bounds["issued_at_to"])
            and ("due_on_from" not in bounds or r["due_on"] >= bounds["due_on_from"])
            and ("due_on_to" not in bounds or r["due_on"] < bounds["due_on_to"])]

    def key(r):
        return [SORTS[field](r), r["id"]]

    rows.sort(key=key, reverse=descending)
    if q.after is not None:
        rows = [r for r in rows if (key(r) < q.after if descending else key(r) > q.after)]
    items = rows[: q.limit]
    next_cursor = encode_cursor({"k": key(items[-1]), "f": f}) if len(rows) > q.limit else None
    return Response(200, {"data": [invoice_out(r) for r in items], "next_cursor": next_cursor})


def get_invoice(req) -> Response:
    principal = authenticate(req)
    marina = req.store.get("marinas", req.params["marina_id"])
    if marina is None:
        raise not_found("marina")
    if principal.marina_id != marina["id"] or principal.role not in ("staff", "owner"):
        raise forbidden()
    row = req.store.get("invoices", req.params["invoice_id"])
    if row is None:
        raise not_found("invoice")
    if row["marina_id"] != marina["id"]:
        raise forbidden()
    if principal.role == "owner" and row["owner_id"] != principal.owner_id:
        raise forbidden()
    return Response(200, invoice_out(row), {"ETag": etag(row)})


def register(router) -> None:
    router.add("GET", "/v1/marinas/{marina_id}/invoices", list_invoices)
    router.add("GET", "/v1/marinas/{marina_id}/invoices/{invoice_id}", get_invoice)
