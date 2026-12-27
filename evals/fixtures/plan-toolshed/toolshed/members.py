"""The members file.

members.db has one member per line:

    member_id|name|email|tier

Rows imported from the 2019 paper register have only three fields (no tier). Those
members are on the basic tier.
"""

import os
from dataclasses import dataclass

from toolshed import config

VALID_TIERS = ("basic", "plus")


@dataclass
class Member:
    member_id: str
    name: str
    email: str
    tier: str


def _default_path():
    return config.data_path(config.MEMBERS_FILE)


def _parse(line):
    parts = [p.strip() for p in line.split("|")]
    if len(parts) == 3:
        member_id, name, email = parts
        tier = "basic"
    elif len(parts) == 4:
        member_id, name, email, tier = parts
        tier = tier.lower() or "basic"
    else:
        raise ValueError(f"bad member row: {line!r}")
    if tier not in VALID_TIERS:
        raise ValueError(f"unknown tier {tier!r} for member {member_id}")
    return Member(member_id, name, email, tier)


def list_members(path=None):
    path = path or _default_path()
    if not os.path.exists(path):
        return []
    members = []
    with open(path, encoding="utf-8") as fh:
        for line in fh:
            line = line.rstrip("\n")
            if line.strip() and not line.startswith("#"):
                members.append(_parse(line))
    return members


def load_member(member_id, path=None):
    for member in list_members(path):
        if member.member_id == member_id:
            return member
    raise KeyError(f"no member {member_id}")


def add_member(member_id, name, email, tier="basic", path=None):
    if tier not in VALID_TIERS:
        raise ValueError(f"unknown tier {tier!r}")
    if any(m.member_id == member_id for m in list_members(path)):
        raise ValueError(f"member {member_id} exists")
    path = path or _default_path()
    with open(path, "a", encoding="utf-8") as fh:
        fh.write(f"{member_id}|{name}|{email}|{tier}\n")
    return Member(member_id, name, email, tier)
