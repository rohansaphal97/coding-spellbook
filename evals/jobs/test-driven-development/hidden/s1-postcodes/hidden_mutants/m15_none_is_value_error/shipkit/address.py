"""Country codes, address checks and the address lines printed on labels."""

from __future__ import annotations

import re
from dataclasses import replace

from .errors import InvalidAddress, InvalidPostcode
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

POSTCODE_COUNTRIES = ("US", "CA", "GB", "NL", "DE")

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


_US = re.compile(r"(\d{5})(?:[- ]?(\d{4}))?")
_CA = re.compile(r"([A-Z]\d[A-Z]) ?(\d[A-Z]\d)")
_CA_UNUSED = set("DFIOQU")
_GB_OUTWARD = re.compile(r"[A-Z]\d|[A-Z]\d\d|[A-Z][A-Z]\d|[A-Z][A-Z]\d\d|[A-Z]\d[A-Z]|[A-Z][A-Z]\d[A-Z]")
_GB_INWARD = re.compile(r"\d[ABD-HJLNP-UW-Z]{2}")
_NL = re.compile(r"([1-9]\d{3}) ?([A-Z]{2})")
_NL_UNUSED = {"SA", "SD", "SS"}
_DE = re.compile(r"\d{5}")


def _bad(country: str, raw: str) -> InvalidPostcode:
    return InvalidPostcode(f"{raw!r} is not a valid {country} postcode")


def normalize_postcode(country: str, raw: str) -> str:
    """Check a postcode against its country's format and return its standard form.

    The rules are in docs/postcodes.rst.
    """
    if not isinstance(raw, str):
        raise InvalidPostcode("postcode must be text")
    if not isinstance(country, str):
        raise TypeError("country must be text")
    code = country.strip().upper()
    text = raw.strip().upper()
    if not text:
        raise InvalidPostcode(f"empty postcode for {code}")
    if code == "US":
        m = _US.fullmatch(text)
        if not m or m.group(1) == "00000":
            raise _bad(code, raw)
        return m.group(1) + (f"-{m.group(2)}" if m.group(2) else "")
    if code == "CA":
        m = _CA.fullmatch(text)
        if not m:
            raise _bad(code, raw)
        letters = [ch for ch in m.group(1) + m.group(2) if ch.isalpha()]
        if any(ch in _CA_UNUSED for ch in letters) or text[0] in "WZ":
            raise _bad(code, raw)
        return f"{m.group(1)} {m.group(2)}"
    if code == "GB":
        compact = text.replace(" ", "")
        if compact == "GIR0AA":
            return "GIR 0AA"
        outward, inward = compact[:-3], compact[-3:]
        if not _GB_OUTWARD.fullmatch(outward) or not _GB_INWARD.fullmatch(inward):
            raise _bad(code, raw)
        return f"{outward} {inward}"
    if code == "NL":
        m = _NL.fullmatch(text)
        if not m or m.group(2) in _NL_UNUSED:
            raise _bad(code, raw)
        return f"{m.group(1)} {m.group(2)}"
    if code == "DE":
        if not _DE.fullmatch(text) or text.startswith("00"):
            raise _bad(code, raw)
        return text
    raise InvalidPostcode(f"no postcode rules for country {country!r}")


def check_address(address: Address) -> Address:
    """Return a cleaned copy of the address, or raise InvalidAddress.

    Cleaning: surrounding spaces are removed from every field, runs of spaces become one
    space, the country becomes its two-letter code and the postcode is put in its standard form with
    normalize_postcode (upper-cased only for countries without postcode rules).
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
    if fields["country"] in POSTCODE_COUNTRIES:
        fields["postcode"] = normalize_postcode(fields["country"], fields["postcode"])
    else:
        fields["postcode"] = fields["postcode"].upper()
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
