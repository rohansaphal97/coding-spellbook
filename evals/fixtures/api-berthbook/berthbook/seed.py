"""Demo data for local runs (`python3 -m berthbook.wsgi`)."""
from __future__ import annotations

import datetime as dt

from .store import Store


def demo_store() -> Store:
    s = Store()
    north = s.add_marina("North Quay")
    s.add_marina("Saltmarsh Basin")
    ana = s.add_owner(north["id"], "Ana Example", "ana@example.com", "+31 600 000 001")
    ben = s.add_owner(north["id"], "Ben Example", "ben@example.com")
    s.add_api_key("demo-staff", "staff", north["id"])
    s.add_api_key("demo-owner-ana", "owner", north["id"], owner_id=ana["id"])
    s.add_api_key("demo-partner", "partner", north["id"], partner_id="ptn_sailaway")
    a1 = s.add_berth(north["id"], "A-1", 12, 4.2, nightly_rate_minor=3900)
    s.add_berth(north["id"], "A-2", 14, 4.5, nightly_rate_minor=4500)
    s.add_berth(north["id"], "B-1", 20, 6, nightly_rate_minor=7200, has_power=False)
    tern = s.add_boat(north["id"], ana["id"], "Tern", 9.8, 3.3, "NL-4471")
    s.add_boat(north["id"], ben["id"], "Puffin", 11.2, 3.6, "NL-1188")
    today = s.today()
    s.add_booking(north["id"], a1["id"], tern["id"], today + dt.timedelta(days=3),
                  today + dt.timedelta(days=6), 3 * 3900)
    return s
