"""Parcel prices: volumetric weight, billable weight, rate brackets and surcharges.

The rules are in docs/rates.rst.
"""

from __future__ import annotations

from dataclasses import dataclass
from decimal import ROUND_CEILING, ROUND_HALF_UP, Decimal

from .errors import OverweightError
from .models import Parcel

CENT = Decimal("0.01")
VOLUMETRIC_DIVISOR = Decimal("5000")
LARGE_PARCEL_CM = Decimal("120")

# Zone of each destination country, for parcels sent from the warehouse in NL.
ZONES = {"NL": 1, "DE": 2, "FR": 2, "GB": 3, "IE": 3, "US": 4, "CA": 4}

# (heaviest billable kg in the bracket, price) per zone, lightest bracket first.
STANDARD_BRACKETS = {
    1: [(Decimal("2"), Decimal("4.95")), (Decimal("5"), Decimal("6.95")),
        (Decimal("10"), Decimal("9.95")), (Decimal("20"), Decimal("14.95"))],
    2: [(Decimal("2"), Decimal("8.50")), (Decimal("5"), Decimal("11.50")),
        (Decimal("10"), Decimal("16.00")), (Decimal("20"), Decimal("24.00"))],
    3: [(Decimal("2"), Decimal("11.00")), (Decimal("5"), Decimal("15.00")),
        (Decimal("10"), Decimal("22.00")), (Decimal("20"), Decimal("33.00"))],
    4: [(Decimal("2"), Decimal("19.00")), (Decimal("5"), Decimal("29.00")),
        (Decimal("10"), Decimal("45.00")), (Decimal("20"), Decimal("70.00"))],
}

EXPRESS_FACTOR = Decimal("1.6")
FUEL_SURCHARGE = Decimal("0.08")      # 8 % of the base price
REMOTE_SURCHARGE = Decimal("3.50")    # fixed, for remote postcodes
LARGE_SURCHARGE = Decimal("12.00")    # fixed, for parcels with a long side

# Postcode prefixes that the carrier treats as remote areas.
REMOTE_PREFIXES = {
    "GB": ("HS", "ZE", "KW15", "KW16", "KW17", "PA41", "PA78"),
    "DE": ("18565", "25849", "25859", "25863", "25869", "25938", "26465", "26474", "26486",
           "26548", "26571", "26579", "26757", "27498"),
    "NL": ("1791", "1792", "1793", "1794", "1795", "1796", "1797", "8881", "8882", "8883",
           "8884", "8885", "8891", "8892", "8893", "8894", "8895", "8896", "8897", "8899",
           "9161", "9162", "9163", "9164", "9166"),
}


@dataclass(frozen=True)
class Quote:
    billable_kg: Decimal
    base: Decimal
    fuel: Decimal
    remote: Decimal
    large: Decimal
    total: Decimal


def volumetric_weight(parcel: Parcel) -> Decimal:
    """Length x width x height in cm, divided by 5000, in kg. Not rounded."""
    return parcel.length_cm * parcel.width_cm * parcel.height_cm / VOLUMETRIC_DIVISOR


def billable_weight(parcel: Parcel) -> Decimal:
    """The weight that the price is based on: rounded UP to the next 0.5 kg (rule R2)."""
    kg = max(parcel.weight_kg, volumetric_weight(parcel))
    halves = (kg * 2).quantize(Decimal("1"), rounding=ROUND_CEILING)
    return (halves / 2).quantize(Decimal("0.1"))


def zone_for(country: str) -> int:
    try:
        return ZONES[country]
    except KeyError:
        raise ValueError(f"no rates for country {country!r}") from None


def base_price(zone: int, billable_kg: Decimal, service: str = "standard") -> Decimal:
    """The bracket price for a billable weight in a zone."""
    brackets = STANDARD_BRACKETS[zone]
    if billable_kg >= brackets[-1][0]:
        raise OverweightError(f"{billable_kg} kg is over the {brackets[-1][0]} kg limit")
    for heaviest, price in brackets:
        if billable_kg <= heaviest:  # a bracket includes its upper limit (R3)
            break
    else:
        raise OverweightError(f"{billable_kg} kg is over the {brackets[-1][0]} kg limit")
    if service == "express":
        price = (price * EXPRESS_FACTOR).quantize(CENT, rounding=ROUND_HALF_UP)
    elif service != "standard":
        raise ValueError(f"unknown service {service!r}")
    return price


def is_remote(country: str, postcode: str) -> bool:
    compact = postcode.replace(" ", "").upper()
    return compact.startswith(REMOTE_PREFIXES.get(country, ()))


def is_large(parcel: Parcel) -> bool:
    return max(parcel.sides) > LARGE_PARCEL_CM  # the longest side, strictly more (R8)


def quote(parcel: Parcel, country: str, postcode: str = "", service: str = "standard") -> Quote:
    """The price of one parcel to one address."""
    billable = billable_weight(parcel)
    base = base_price(zone_for(country), billable, service)
    remote = REMOTE_SURCHARGE if is_remote(country, postcode) else Decimal("0.00")
    large = LARGE_SURCHARGE if is_large(parcel) else Decimal("0.00")
    fuel = (base * FUEL_SURCHARGE).quantize(CENT, rounding=ROUND_HALF_UP)  # base only (R6)
    total = (base + fuel + remote + large).quantize(CENT, rounding=ROUND_HALF_UP)
    return Quote(billable, base, fuel, remote, large, total)
