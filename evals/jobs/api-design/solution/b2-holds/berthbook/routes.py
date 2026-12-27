"""Every route of the API. A resource module adds its routes in `register(router)`."""
from __future__ import annotations

from .resources import berths, boats, bookings, holds, invoices, marinas, owners
from .web import Router


def build_router() -> Router:
    router = Router()
    for module in (marinas, berths, boats, owners, bookings, holds, invoices):
        module.register(router)
    return router
