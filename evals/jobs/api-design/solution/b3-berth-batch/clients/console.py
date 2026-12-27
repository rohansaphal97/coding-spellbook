"""The staff console's API code (the harbour office web page)."""
from __future__ import annotations


class ConsoleError(Exception):
    def __init__(self, status: int, body: dict | None) -> None:
        self.status = status
        self.body = body or {}
        super().__init__(f"{status} {self.body.get('error', {}).get('code')}")


class Console:
    def __init__(self, transport, api_key: str, marina_id: str) -> None:
        self.transport = transport
        self.api_key = api_key
        self.marina_id = marina_id

    def _call(self, method: str, tail: str, body: dict | None = None, *, query: dict | None = None,
              headers: dict | None = None, media: str = "application/json"):
        h = {"Authorization": f"Bearer {self.api_key}", **(headers or {})}
        if body is not None:
            h["Content-Type"] = media
        status, out_headers, data = self.transport.send(method, f"/v1/marinas/{self.marina_id}/{tail}",
                                                        query, body, h)
        if status >= 400:
            raise ConsoleError(status, data)
        return status, out_headers, data

    def berths(self, **filters) -> list[dict]:
        out, query = [], dict(filters)
        while True:
            data = self._call("GET", "berths", query=query)[2]
            out.extend(data["data"])
            if data["next_cursor"] is None:
                return out
            query = {**filters, "cursor": data["next_cursor"]}

    def add_berth(self, code: str, length_m: float, width_m: float, nightly_rate_minor: int,
                  has_power: bool = False) -> dict:
        body = {"code": code, "length_m": length_m, "width_m": width_m, "has_power": has_power,
                "nightly_rate": {"amount_minor": nightly_rate_minor, "currency": "EUR"}}
        return self._call("POST", "berths", body)[2]

    def import_berths(self, rows: list[dict]) -> list[dict]:
        """Create berths in batches of 100. Returns one result per row, in order, with `index` counted
        over all rows: {"index", "status", "data"} or {"index", "status", "error"}."""
        results = []
        for start in range(0, len(rows), 100):
            data = self._call("POST", "berths/batch", {"items": rows[start:start + 100]})[2]
            results.extend({**r, "index": r["index"] + start} for r in data["results"])
        return results

    def change_berth(self, berth_id: str, **changes) -> dict:
        _, headers, _ = self._call("GET", f"berths/{berth_id}")
        return self._call("PATCH", f"berths/{berth_id}", changes, headers={"If-Match": headers["ETag"]},
                          media="application/merge-patch+json")[2]

    def remove_berth(self, berth_id: str) -> None:
        _, headers, _ = self._call("GET", f"berths/{berth_id}")
        self._call("DELETE", f"berths/{berth_id}", headers={"If-Match": headers["ETag"]})

    def check_in(self, booking_id: str) -> dict:
        return self._call("POST", f"bookings/{booking_id}/check-in")[2]
