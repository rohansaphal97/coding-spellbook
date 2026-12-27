"""Reservations: a member asks the desk to keep a tool for a pickup date.

reservations.db in the data folder, one reservation per line:

    res_id|member_id|tool_id|pickup_date|state

state is waiting, collected or lapsed.
"""

import os
from dataclasses import dataclass
from datetime import date, timedelta

from toolshed import config, storage
from toolshed.dates import format_date, parse_date, today as _today


class ReservationError(Exception):
    pass


@dataclass
class Reservation:
    res_id: str
    member_id: str
    tool_id: str
    pickup: date
    state: str = "waiting"


def _path():
    return config.data_path(config.RESERVATIONS_FILE)


def list_reservations(path=None):
    path = path or _path()
    if not os.path.exists(path):
        return []
    out = []
    with open(path, encoding="utf-8") as fh:
        for line in fh:
            if not line.strip() or line.startswith("#"):
                continue
            res_id, member_id, tool_id, pickup_s, state = line.rstrip("\n").split("|")
            out.append(Reservation(res_id, member_id, tool_id, parse_date(pickup_s), state))
    return out


def _write(items, path=None):
    path = path or _path()
    tmp = f"{path}.tmp"
    with open(tmp, "w", encoding="utf-8") as fh:
        fh.write("# res_id|member_id|tool_id|pickup_date|state\n")
        for r in items:
            fh.write(f"{r.res_id}|{r.member_id}|{r.tool_id}|{format_date(r.pickup)}|{r.state}\n")
    os.replace(tmp, path)


def reserve(member_id, tool_id, pickup):
    items = list_reservations()
    if any(r.tool_id == tool_id and r.pickup == pickup and r.state == "waiting" for r in items):
        raise ReservationError(f"tool {tool_id} is already reserved for {format_date(pickup)}")
    highest = max((int(r.res_id[1:]) for r in items), default=0)
    res = Reservation(f"R{highest + 1:04d}", member_id, tool_id, pickup)
    items.append(res)
    _write(items)
    return res


def is_reserved(tool_id, after):
    return any(r.tool_id == tool_id and r.state == "waiting" and r.pickup >= after
               for r in list_reservations())


def fulfil(res_id, today=None):
    """The member collects the reserved tool: the reservation becomes a loan."""
    today = today or _today()
    items = list_reservations()
    for res in items:
        if res.res_id == res_id:
            break
    else:
        raise ReservationError(f"no reservation {res_id}")
    if res.state != "waiting":
        raise ReservationError(f"reservation {res_id} is {res.state}")
    loans = storage.read_loans()
    if any(l.tool_id == res.tool_id and l.is_open for l in loans):
        raise ReservationError(f"tool {res.tool_id} has not come back yet")
    loan = storage.Loan(
        loan_id=storage.next_loan_id(loans),
        member_id=res.member_id,
        tool_id=res.tool_id,
        out_date=today,
        due_date=today + timedelta(days=config.LOAN_DAYS),
    )
    storage.append_loan(loan)
    res.state = "collected"
    _write(items)
    return loan


def lapse_old(today=None):
    """Mark reservations as lapsed when the member did not come. Returns how many lapsed."""
    today = today or _today()
    items = list_reservations()
    n = 0
    for r in items:
        if r.state == "waiting" and r.pickup + timedelta(days=config.RESERVATION_HOLD_DAYS) < today:
            r.state = "lapsed"
            n += 1
    if n:
        _write(items)
    return n
