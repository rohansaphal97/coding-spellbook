"""Country codes, address checks and the address lines printed on labels."""

from __future__ import annotations

from dataclasses import replace

from .errors import InvalidAddress
from .models import Address

COUNTRIES = {
    "US": "United States",
    "CA": "Canada",
    "GB": "United Kingdom",
    "NL": "Netherlands",
    "DE": "Germany",
    "FR": "France",
    "IE": "Ireland",
}

# Other names that customers type into the country box.
_ALIASES = {
    "USA": "US",
    "UNITED STATES": "US",
    "UK": "GB",
    "GREAT BRITAIN": "GB",
    "ENGLAND": "GB",
    "HOLLAND": "NL",
    "GERMANY": "DE",
    "DEUTSCHLAND": "DE",
}

MAX_LINE = 35  # the carrier prints at most 35 characters per label line


def normalize_country(text: str) -> str:
    """'us', ' United States ', 'UK' -> the two-letter code. Unknown -> InvalidAddress."""
    if not isinstance(text, str):
        raise TypeError("country must be text")
    key = " ".join(text.split()).upper()
    code = _ALIASES.get(key, key)
    if code not in COUNTRIES:
        raise InvalidAddress(f"unknown country {text!r}")
    return code


def _clean_postcode(raw: str) -> str:
    # Used until the per-country rules in docs/postcodes.rst are in place.
    return " ".join(raw.split()).upper()


def check_address(address: Address) -> Address:
    """Return a cleaned copy of the address, or raise InvalidAddress.

    Cleaning: surrounding spaces are removed from every field, runs of spaces become one
    space, the country becomes its two-letter code and the postcode is upper-cased.
    """
    fields = {}
    for name in ("name", "line1", "line2", "city", "postcode", "country", "phone"):
        value = getattr(address, name)
        if not isinstance(value, str):
            raise InvalidAddress(f"{name} must be text")
        fields[name] = " ".join(value.split())
    for name in ("name", "line1", "city", "postcode", "country"):
        if not fields[name]:
            raise InvalidAddress(f"{name} is required")
    for name in ("name", "line1", "line2", "city"):
        if len(fields[name]) > MAX_LINE:
            raise InvalidAddress(f"{name} is longer than {MAX_LINE} characters")
    fields["country"] = normalize_country(fields["country"])
    fields["postcode"] = _clean_postcode(fields["postcode"])
    return replace(address, **fields)


def label_lines(address: Address) -> list[str]:
    """The lines printed in the address block of a label, top to bottom.

    The postcode goes before the city in NL, DE and FR, and after it elsewhere. The country
    name is printed in capitals on the last line.
    """
    a = check_address(address)
    lines = [a.name, a.line1]
    if a.line2:
        lines.append(a.line2)
    if a.country in ("NL", "DE", "FR"):
        lines.append(f"{a.postcode} {a.city}")
    elif a.country == "GB":
        lines.append(a.city.upper())
        lines.append(a.postcode)
    else:
        lines.append(f"{a.city} {a.postcode}")
    lines.append(COUNTRIES[a.country].upper())
    return lines
