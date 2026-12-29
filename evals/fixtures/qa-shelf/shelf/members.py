"""A read-only view of the member accounts for the members page (no password hashes)."""

from __future__ import annotations

from dataclasses import dataclass

from .users import UserStore


@dataclass(frozen=True)
class Member:
    email: str
    admin: bool
    active: bool


def list_members(users: UserStore) -> list[Member]:
    out = []
    for email, record in sorted(users._load().items()):
        fields = {k: v for k, v in record.items() if k != "password"}
        out.append(Member(email=email, **fields))
    return out
