"""Turn an order into a shipment plan: the box, the parcel, the price and the ship date."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from decimal import Decimal

from .address import check_address
from .calendar import BusinessCalendar
from .errors import InvalidParcel
from .models import Box, Order, Parcel
from .packing import STANDARD_BOXES, fits_as_given, total_weight
from .rates import Quote, quote


@dataclass(frozen=True)
class ShipmentPlan:
    order_id: str
    box: Box
    parcel: Parcel
    quote: Quote
    ship_on: date


def parcel_for(box: Box, contents_kg: Decimal) -> Parcel:
    """The closed parcel: outer size is the inner size plus 1 cm of cardboard on each side."""
    wall = Decimal("2")
    return Parcel(box.length_cm + wall, box.width_cm + wall, box.height_cm + wall,
                  contents_kg + box.tare_kg)


def plan_shipment(order: Order, calendar: BusinessCalendar, boxes: list[Box] | None = None,
                  ship_on: date | None = None) -> ShipmentPlan:
    """Plan one parcel for an order with exactly one item.

    Orders with more items are split by ops by hand for now.
    """
    if len(order.items) != 1:
        raise InvalidParcel("only single-item orders can be planned automatically")
    address = check_address(order.address)
    item = order.items[0]
    boxes = STANDARD_BOXES if boxes is None else boxes
    box = next((b for b in boxes if b.active and fits_as_given(item, b)), None)
    if box is None:
        raise InvalidParcel(f"no box fits item {item.sku}")
    parcel = parcel_for(box, total_weight(order.items))
    price = quote(parcel, address.country, address.postcode, order.service)
    if ship_on is None:
        if order.placed_at is None:
            raise ValueError("order has no placed_at and no ship_on was given")
        ship_on = calendar.next_business_day(order.placed_at.date())
    return ShipmentPlan(order.order_id, box, parcel, price, ship_on)


def manifest_row(plan: ShipmentPlan, order: Order) -> dict:
    """The manifest row for a planned shipment (see shipkit.manifest)."""
    a = check_address(order.address)
    return {
        "order_id": plan.order_id,
        "name": a.name,
        "line1": a.line1,
        "city": a.city,
        "postcode": a.postcode,
        "country": a.country,
        "weight_kg": plan.parcel.weight_kg,
        "service": order.service,
        "price": plan.quote.total,
    }
