"""In-memory storage. Rows are plain dicts; dates are datetime.date, times are aware datetimes."""
from __future__ import annotations

import datetime as dt
from typing import Callable

PREFIXES = {
    "marinas": "mar", "owners": "own", "boats": "bot", "berths": "brt",
    "bookings": "bkg", "invoices": "inv",
}


def utc_now() -> dt.datetime:
    return dt.datetime.now(dt.timezone.utc)


class Store:
    def __init__(self, clock: Callable[[], dt.datetime] | None = None) -> None:
        self.clock = clock or utc_now
        self.tables: dict[str, dict[str, dict]] = {}
        self.api_keys: dict[str, dict] = {}
        self.legacy_booking_keys: dict[str, dict] = {}
        self._numbers: dict[str, int] = {}

    # -- time ------------------------------------------------------------------------------------

    def now(self) -> dt.datetime:
        return self.clock()

    def today(self) -> dt.date:
        return self.now().astimezone(dt.timezone.utc).date()

    # -- generic rows ----------------------------------------------------------------------------

    def new_id(self, prefix: str) -> str:
        self._numbers[prefix] = self._numbers.get(prefix, 0) + 1
        return f"{prefix}_{self._numbers[prefix]:04d}"

    def insert(self, table: str, fields: dict, prefix: str | None = None) -> dict:
        now = self.now()
        row = {"id": self.new_id(prefix or PREFIXES[table]), **fields,
               "version": 1, "created_at": now, "updated_at": now}
        self.tables.setdefault(table, {})[row["id"]] = row
        return row

    def get(self, table: str, row_id: str) -> dict | None:
        return self.tables.get(table, {}).get(row_id)

    def rows(self, table: str, **equal) -> list[dict]:
        return [r for r in self.tables.get(table, {}).values()
                if all(r.get(k) == v for k, v in equal.items())]

    def update(self, table: str, row_id: str, changes: dict) -> dict:
        row = self.tables[table][row_id]
        row.update(changes)
        row["version"] += 1
        row["updated_at"] = self.now()
        return row

    def delete(self, table: str, row_id: str) -> None:
        del self.tables[table][row_id]

    # -- setup helpers (seed data and tests) -----------------------------------------------------

    def add_marina(self, name: str) -> dict:
        return self.insert("marinas", {"name": name})

    def add_api_key(self, key: str, role: str, marina_id: str, *, owner_id: str | None = None,
                    partner_id: str | None = None) -> None:
        self.api_keys[key] = {"role": role, "marina_id": marina_id, "owner_id": owner_id,
                              "partner_id": partner_id}

    def add_owner(self, marina_id: str, name: str, email: str, phone: str | None = None) -> dict:
        return self.insert("owners", {"marina_id": marina_id, "name": name, "email": email, "phone": phone})

    def add_boat(self, marina_id: str, owner_id: str, name: str, length: float, beam: float,
                 registration: str) -> dict:
        return self.insert("boats", {"marina_id": marina_id, "owner_id": owner_id, "name": name,
                                     "length": length, "beam": beam, "registration": registration})

    def add_berth(self, marina_id: str, code: str, length_m: float, width_m: float, *,
                  has_power: bool = True, nightly_rate_minor: int = 4500, status: str = "active") -> dict:
        return self.insert("berths", {"marina_id": marina_id, "code": code, "length_m": length_m,
                                      "width_m": width_m, "has_power": has_power,
                                      "nightly_rate": {"amount_minor": nightly_rate_minor, "currency": "EUR"},
                                      "status": status})

    def add_booking(self, marina_id: str, berth_id: str, boat_id: str | None, arrival: dt.date,
                    departure: dt.date, price_minor: int, *, status: str = "confirmed",
                    created_by: str | None = None) -> dict:
        return self.insert("bookings", {"marina_id": marina_id, "berth_id": berth_id, "boat_id": boat_id,
                                        "arrival": arrival, "departure": departure,
                                        "price_minor": price_minor, "status": status,
                                        "created_by": created_by})

    def add_invoice(self, marina_id: str, owner_id: str, booking_id: str | None, status: str,
                    issued_at: dt.datetime, due_on: dt.date, total_minor: int) -> dict:
        return self.insert("invoices", {"marina_id": marina_id, "owner_id": owner_id,
                                        "booking_id": booking_id, "status": status,
                                        "issued_at": issued_at, "due_on": due_on,
                                        "total_minor": total_minor})
