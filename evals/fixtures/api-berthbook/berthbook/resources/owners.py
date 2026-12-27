"""Owners.

GET /v1/marinas/{marina_id}/owners/{owner_id}   staff: any owner of the marina; owner: only self
"""
from __future__ import annotations

from ..auth import context, in_marina
from ..concurrency import etag
from ..web import Response, not_found
from ..wire import ts


def owner_out(row: dict) -> dict:
    return {"id": row["id"], "marina_id": row["marina_id"], "name": row["name"], "email": row["email"],
            "phone": row["phone"], "created_at": ts(row["created_at"])}


def get_owner(req) -> Response:
    principal, marina = context(req, "staff", "owner")
    row = in_marina(req.store.get("owners", req.params["owner_id"]), marina)
    if row is None or (principal.role == "owner" and row["id"] != principal.owner_id):
        raise not_found("owner")
    return Response(200, owner_out(row), {"ETag": etag(row)})


def register(router) -> None:
    router.add("GET", "/v1/marinas/{marina_id}/owners/{owner_id}", get_owner)
