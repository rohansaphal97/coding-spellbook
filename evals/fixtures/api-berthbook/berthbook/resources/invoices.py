"""Invoices.

GET /v1/marinas/{marina_id}/invoices/{invoice_id}   staff: any; owner: own invoices
"""
from __future__ import annotations

from ..auth import authenticate
from ..web import Response, forbidden, not_found
from ..wire import day, ts

STATUSES = ("open", "paid", "overdue", "void")


def invoice_out(row: dict) -> dict:
    return {
        "id": row["id"], "marina_id": row["marina_id"], "owner_id": row["owner_id"],
        "booking_id": row["booking_id"], "status": row["status"], "issued_at": ts(row["issued_at"]),
        "due_on": day(row["due_on"]), "total_eur": row["total_minor"] / 100,
    }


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
    return Response(200, invoice_out(row))


def register(router) -> None:
    router.add("GET", "/v1/marinas/{marina_id}/invoices/{invoice_id}", get_invoice)
