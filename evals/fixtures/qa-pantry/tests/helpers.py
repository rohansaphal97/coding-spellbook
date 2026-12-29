from datetime import date

from pantry.models import Item


def lot(sku="RICE", qty=1000, expires="2025-03-10", location="main", unit="g", name=None):
    return Item(sku=sku, name=name or sku.title(), qty=qty, unit=unit, expires=date.fromisoformat(expires),
                location=location)
