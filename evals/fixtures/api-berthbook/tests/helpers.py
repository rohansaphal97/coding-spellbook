from __future__ import annotations

import datetime as dt
import json

from berthbook.app import App
from berthbook.store import Store


class FixedClock:
    def __init__(self, start: str = "2026-03-10T09:00:00.250000") -> None:
        self.now = dt.datetime.fromisoformat(start).replace(tzinfo=dt.timezone.utc)

    def __call__(self) -> dt.datetime:
        return self.now

    def tick(self, seconds: float = 1) -> None:
        self.now += dt.timedelta(seconds=seconds)


class World:
    """Two marinas, keys for every role, two owners with a boat each, three berths."""

    def __init__(self) -> None:
        self.clock = FixedClock()
        self.store = Store(clock=self.clock)
        self.app = App(self.store)
        s = self.store
        self.marina = s.add_marina("North Quay")
        self.other_marina = s.add_marina("Saltmarsh Basin")
        m = self.marina["id"]
        self.ana = s.add_owner(m, "Ana", "ana@example.com", "+31 600 000 001")
        self.ben = s.add_owner(m, "Ben", "ben@example.com")
        s.add_api_key("staff-key", "staff", m)
        s.add_api_key("ana-key", "owner", m, owner_id=self.ana["id"])
        s.add_api_key("ben-key", "owner", m, owner_id=self.ben["id"])
        s.add_api_key("partner-key", "partner", m, partner_id="ptn_sail")
        s.add_api_key("partner2-key", "partner", m, partner_id="ptn_wave")
        s.add_api_key("other-staff-key", "staff", self.other_marina["id"])
        self.tern = s.add_boat(m, self.ana["id"], "Tern", 9.8, 3.3, "NL-4471")
        self.puffin = s.add_boat(m, self.ben["id"], "Puffin", 11.2, 3.6, "NL-1188")
        self.a1 = s.add_berth(m, "A-1", 12, 4.2, nightly_rate_minor=3900)
        self.a2 = s.add_berth(m, "A-2", 14, 4.5, nightly_rate_minor=4500)
        self.b1 = s.add_berth(m, "B-1", 20, 6, nightly_rate_minor=7200, has_power=False)

    def path(self, tail: str = "") -> str:
        return f"/v1/marinas/{self.marina['id']}" + (f"/{tail}" if tail else "")

    def call(self, method: str, path: str, payload=None, *, key: str | None = "staff-key",
             query: dict | None = None, headers: dict | None = None, media: str = "application/json"):
        h = dict(headers or {})
        if key:
            h["Authorization"] = f"Bearer {key}"
        body = None
        if payload is not None:
            body = payload if isinstance(payload, bytes) else json.dumps(payload).encode()
            h.setdefault("Content-Type", media)
        return self.app.handle(method, path, query or {}, body, h)


def codes(body: dict) -> set[tuple[str, str]]:
    return {(d["field"], d["code"]) for d in body["error"]["details"]}
