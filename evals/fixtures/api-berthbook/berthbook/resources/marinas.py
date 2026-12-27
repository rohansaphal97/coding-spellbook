"""GET /v1/marinas/{marina_id}"""
from __future__ import annotations

from ..auth import context
from ..concurrency import etag
from ..web import Response
from ..wire import ts


def marina_out(row: dict) -> dict:
    return {"id": row["id"], "name": row["name"], "created_at": ts(row["created_at"])}


def get_marina(req) -> Response:
    _, marina = context(req, "staff", "owner", "partner")
    return Response(200, marina_out(marina), {"ETag": etag(marina)})


def register(router) -> None:
    router.add("GET", "/v1/marinas/{marina_id}", get_marina)
