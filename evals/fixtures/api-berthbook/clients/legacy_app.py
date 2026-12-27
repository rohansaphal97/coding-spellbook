"""API code of the owner app, releases 3.x (2025). Many boats still run these releases, and the app
stores cannot push an update to them, so this code must keep working against the live API."""
from __future__ import annotations


class AppError(Exception):
    pass


class OwnerApp:
    def __init__(self, transport, api_key: str, marina_id: str) -> None:
        self.transport = transport
        self.api_key = api_key
        self.marina_id = marina_id

    def _get(self, tail: str, query: dict | None = None) -> dict:
        status, _, body = self.transport.send("GET", f"/v1/marinas/{self.marina_id}/{tail}", query,
                                              None, {"Authorization": f"Bearer {self.api_key}"})
        if status != 200:
            raise AppError(f"GET {tail}: {status}")
        return body

    def _write(self, method: str, tail: str, body: dict) -> dict:
        status, _, data = self.transport.send(method, f"/v1/marinas/{self.marina_id}/{tail}", None, body,
                                              {"Authorization": f"Bearer {self.api_key}",
                                               "Content-Type": "application/json"})
        if status not in (200, 201):
            raise AppError(f"{method} {tail}: {status} {data}")
        return data

    @staticmethod
    def _boat(b: dict) -> dict:
        return {"id": b["id"], "name": b["name"], "length": float(b["length"]), "beam": float(b["beam"]),
                "registration": b["registration"]}

    def my_boats(self) -> list[dict]:
        data = self._get("boats")
        boats = [self._boat(b) for b in data["boats"]]
        page = data["page"]
        while page * data["per_page"] < data["total"]:
            page += 1
            data = self._get("boats", {"page": str(page)})
            boats.extend(self._boat(b) for b in data["boats"])
        return boats

    def boat(self, boat_id: str) -> dict:
        return self._boat(self._get(f"boats/{boat_id}"))

    def register_boat(self, name: str, length: float, beam: float, registration: str) -> str:
        data = self._write("POST", "boats", {"name": name, "length": length, "beam": beam,
                                            "registration": registration})
        return data["id"]

    def rename_boat(self, boat_id: str, name: str) -> dict:
        b = self.boat(boat_id)
        data = self._write("PUT", f"boats/{boat_id}", {"name": name, "length": b["length"], "beam": b["beam"],
                                                     "registration": b["registration"]})
        return self._boat(data)

    def bookings(self) -> list[dict]:
        return [{"id": b["id"], "arrival": b["arrival"], "departure": b["departure"], "status": b["status"]}
                for b in self._get("bookings")["bookings"]]

    def booking(self, booking_id: str) -> dict:
        b = self._get(f"bookings/{booking_id}")
        return {"id": b["id"], "arrival": b["arrival"], "departure": b["departure"], "status": b["status"],
                "price": b["price"]["amount_minor"] / 100}

    def invoice(self, invoice_id: str) -> dict:
        i = self._get(f"invoices/{invoice_id}")
        return {"id": i["id"], "status": i["status"], "due_on": i["due_on"], "total": float(i["total_eur"])}
