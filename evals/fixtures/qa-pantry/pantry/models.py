"""Data types for the pantry inventory."""

from __future__ import annotations

from dataclasses import asdict, dataclass
from datetime import date


@dataclass(frozen=True)
class Item:
    """One lot of one SKU: all units of it share one expiry date and one location."""

    sku: str
    name: str
    qty: int  # base units: grams ("g") or pieces ("pc")
    unit: str
    expires: date
    location: str = "main"

    def to_dict(self) -> dict:
        d = asdict(self)
        d["expires"] = self.expires.isoformat()
        return d

    @classmethod
    def from_dict(cls, d: dict) -> "Item":
        return cls(sku=d["sku"], name=d["name"], qty=int(d["qty"]), unit=d["unit"],
                   expires=date.fromisoformat(d["expires"]), location=d.get("location", "main"))
