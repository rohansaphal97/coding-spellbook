"""Crew of a boat: the people who may take the boat out.

GET    /v1/marinas/{marina_id}/boats/{boat_id}/crew
POST   /v1/marinas/{marina_id}/boats/{boat_id}/crew
GET    /v1/marinas/{marina_id}/boats/{boat_id}/crew/{crew_id}
PATCH  /v1/marinas/{marina_id}/boats/{boat_id}/crew/{crew_id}
DELETE /v1/marinas/{marina_id}/boats/{boat_id}/crew/{crew_id}

Staff: every boat of the marina. Owner: own boats only (others are 404). Partner: 403.
"""
from __future__ import annotations

from ..auth import context, in_marina
from ..concurrency import check_if_match, etag
from ..fields import Fields
from ..paging import ListQuery
from ..web import Response, not_found
from ..wire import day, ts

ROLES = ("skipper", "crew")


def crew_fields(body: dict, *, partial: bool = False) -> Fields:
    f = Fields(body, partial=partial)
    f.string("name", max_len=60)
    f.string("phone", required=False, nullable=True, max_len=20)
    f.enum("role", ROLES, required=False)
    f.date("certificate_expires", required=False, nullable=True)
    return f


def crew_out(row: dict) -> dict:
    return {"id": row["id"], "boat_id": row["boat_id"], "name": row["name"], "phone": row["phone"],
            "role": row["role"], "certificate_expires": day(row["certificate_expires"]),
            "created_at": ts(row["created_at"]), "updated_at": ts(row["updated_at"])}


def crew_path(marina_id: str, row: dict) -> str:
    return f"/v1/marinas/{marina_id}/boats/{row['boat_id']}/crew/{row['id']}"


def _boat(req, principal, marina) -> dict:
    boat = in_marina(req.store.get("boats", req.params["boat_id"]), marina)
    if boat is None or (principal.role == "owner" and boat["owner_id"] != principal.owner_id):
        raise not_found("boat")
    return boat


def _member(req, boat: dict) -> dict:
    row = req.store.get("crew", req.params["crew_id"])
    if row is None or row["boat_id"] != boat["id"]:
        raise not_found("crew member")
    return row


def list_crew(req) -> Response:
    principal, marina = context(req, "staff", "owner")
    boat = _boat(req, principal, marina)
    q = ListQuery(req)
    items, next_cursor = q.page(req.store.rows("crew", boat_id=boat["id"]))
    return Response(200, {"data": [crew_out(r) for r in items], "next_cursor": next_cursor})


def create_crew(req) -> Response:
    principal, marina = context(req, "staff", "owner")
    boat = _boat(req, principal, marina)
    values = crew_fields(req.json()).done()
    row = req.store.insert("crew", {"marina_id": marina["id"], "boat_id": boat["id"], "phone": None,
                                    "role": "crew", "certificate_expires": None, **values}, prefix="crw")
    return Response(201, crew_out(row), {"Location": crew_path(marina["id"], row), "ETag": etag(row)})


def get_crew(req) -> Response:
    principal, marina = context(req, "staff", "owner")
    row = _member(req, _boat(req, principal, marina))
    return Response(200, crew_out(row), {"ETag": etag(row)})


def patch_crew(req) -> Response:
    principal, marina = context(req, "staff", "owner")
    row = _member(req, _boat(req, principal, marina))
    body = req.merge_patch()
    check_if_match(req, row)
    values = crew_fields(body, partial=True).done()
    if values:
        row = req.store.update("crew", row["id"], values)
    return Response(200, crew_out(row), {"ETag": etag(row)})


def delete_crew(req) -> Response:
    principal, marina = context(req, "staff", "owner")
    row = _member(req, _boat(req, principal, marina))
    check_if_match(req, row)
    req.store.delete("crew", row["id"])
    return Response(204)


def register(router) -> None:
    base = "/v1/marinas/{marina_id}/boats/{boat_id}/crew"
    router.add("GET", base, list_crew)
    router.add("POST", base, create_crew)
    router.add("GET", base + "/{crew_id}", get_crew)
    router.add("PATCH", base + "/{crew_id}", patch_crew)
    router.add("DELETE", base + "/{crew_id}", delete_crew)
