"""Who is calling, and may they? (docs/api-guidelines.rst rules 6 and 7)."""
from __future__ import annotations

from dataclasses import dataclass

from .web import ApiError, forbidden, not_found

ROLES = ("staff", "owner", "partner")


@dataclass(frozen=True)
class Principal:
    key: str
    role: str
    marina_id: str
    owner_id: str | None = None
    partner_id: str | None = None


def authenticate(req) -> Principal:
    scheme, _, token = (req.header("Authorization") or "").partition(" ")
    row = req.store.api_keys.get(token.strip()) if scheme.lower() == "bearer" else None
    if row is None:
        raise ApiError(401, "unauthenticated", "Send a valid API key as `Authorization: Bearer <key>`.",
                       headers={"WWW-Authenticate": 'Bearer realm="berthbook"'})
    return Principal(token.strip(), row["role"], row["marina_id"], row.get("owner_id"), row.get("partner_id"))


def marina_for(req, principal: Principal) -> dict:
    """The marina in the path. Another marina is invisible: 404, as if it did not exist."""
    marina = req.store.get("marinas", req.params.get("marina_id", ""))
    if marina is None or marina["id"] != principal.marina_id:
        raise not_found("marina")
    return marina


def require_role(principal: Principal, *roles: str) -> None:
    if principal.role not in roles:
        raise forbidden()


def context(req, *roles: str) -> tuple[Principal, dict]:
    """401, then 404 for the marina, then 403 for the role, in the order of rule 7."""
    principal = authenticate(req)
    marina = marina_for(req, principal)
    require_role(principal, *roles)
    return principal, marina


def in_marina(row: dict | None, marina: dict) -> dict | None:
    """`row` if it belongs to `marina`, else None (callers answer 404)."""
    if row is None or row.get("marina_id") != marina["id"]:
        return None
    return row
