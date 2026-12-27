"""The client library that partner booking sites use (published to partners as `berthbook-partner`).

Partners call us from their own servers over the public internet and retry on timeouts.
"""
from __future__ import annotations

import uuid

from .transport import TransportTimeout


class PartnerError(Exception):
    def __init__(self, status: int, body: dict | None) -> None:
        self.status = status
        self.body = body or {}
        self.code = self.body.get("error", {}).get("code")
        super().__init__(f"{status} {self.code}")


class PartnerClient:
    ATTEMPTS = 3

    def __init__(self, transport, api_key: str, marina_id: str, new_key=None) -> None:
        self.transport = transport
        self.api_key = api_key
        self.marina_id = marina_id
        self.new_key = new_key or (lambda: uuid.uuid4().hex)

    def _path(self, tail: str) -> str:
        return f"/v1/marinas/{self.marina_id}/{tail}"

    def _send(self, method: str, path: str, body: dict | None = None, *, query: dict | None = None,
              headers: dict | None = None, idempotent: bool = False):
        """Send one request; return (status, headers, body). GETs and requests marked idempotent are
        retried after a timeout, with the same Idempotency-Key on every attempt."""
        headers = {"Authorization": f"Bearer {self.api_key}", **(headers or {})}
        if body is not None:
            headers.setdefault("Content-Type", "application/json")
        if idempotent:
            headers["Idempotency-Key"] = self.new_key()
        attempts = self.ATTEMPTS if (idempotent or method == "GET") else 1
        for attempt in range(attempts):
            try:
                status, out_headers, data = self.transport.send(method, path, query, body, headers)
            except TransportTimeout:
                if attempt == attempts - 1:
                    raise
                continue
            if status >= 400:
                raise PartnerError(status, data)
            return status, out_headers, data
        raise AssertionError("unreachable")

    def berths(self, **filters) -> list[dict]:
        out, query = [], dict(filters)
        while True:
            _, _, data = self._send("GET", self._path("berths"), query=query)
            out.extend(data["data"])
            if not data["next_cursor"]:
                return out
            query = {**filters, "cursor": data["next_cursor"]}

    def berth(self, berth_id: str) -> dict:
        return self._send("GET", self._path(f"berths/{berth_id}"))[2]

    def book(self, berth_id: str, arrival: str, departure: str, boat_id: str | None = None) -> dict:
        body = {"berth_id": berth_id, "arrival": arrival, "departure": departure}
        if boat_id:
            body["boat_id"] = boat_id
        return self._send("POST", self._path("bookings"), body, idempotent=True)[2]

    def booking(self, booking_id: str) -> dict:
        return self._send("GET", self._path(f"bookings/{booking_id}"))[2]

    def bookings(self) -> list[dict]:
        return self._send("GET", self._path("bookings"))[2]["bookings"]

    def cancel(self, booking_id: str, reason: str | None = None) -> dict:
        """Cancel a booking that this partner made; returns the cancelled booking with its refund."""
        _, headers, _ = self._send("GET", self._path(f"bookings/{booking_id}"))
        etag = next(v for k, v in headers.items() if k.lower() == "etag")
        body = {} if reason is None else {"reason": reason}
        return self._send("POST", self._path(f"bookings/{booking_id}/cancel"), body,
                          headers={"If-Match": etag}, idempotent=True)[2]
