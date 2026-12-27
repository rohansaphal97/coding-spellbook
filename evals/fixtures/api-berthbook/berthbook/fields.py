"""Request-body validation (docs/api-guidelines.rst rule 10).

    f = Fields(body)                      # or Fields(body, partial=True) for a merge patch
    f.string("name", max_len=60)
    f.number("length_m", minimum=2, maximum=100)
    values = f.done()                     # raises ValidationFailed (422) with every problem

`values` holds only the fields that were present (and valid), trimmed and converted.
"""
from __future__ import annotations

import datetime as dt
import re

from .web import ApiError

DATE_RE = re.compile(r"\d{4}-\d{2}-\d{2}")
CURRENCIES = ("EUR",)


def detail(field: str, code: str, message: str, where: str = "body") -> dict:
    return {"in": where, "field": field, "code": code, "message": message}


class ValidationFailed(ApiError):
    def __init__(self, details: list[dict]) -> None:
        super().__init__(422, "validation_failed", "The request is not valid.", details)


class Fields:
    def __init__(self, body: dict, *, partial: bool = False, prefix: str = "") -> None:
        self.body = body
        self.partial = partial
        self.prefix = prefix
        self.problems: list[dict] = []
        self.values: dict = {}
        self.known: set[str] = set()

    # -- helpers ---------------------------------------------------------------------------------

    def pointer(self, name: str) -> str:
        return f"{self.prefix}/{name}"

    def add(self, name: str, code: str, message: str) -> None:
        self.problems.append(detail(self.pointer(name), code, message))

    def _take(self, name: str, required: bool, nullable: bool):
        """(present, value). Records `required` and `null_not_allowed` problems."""
        self.known.add(name)
        if name not in self.body:
            if required and not self.partial:
                self.add(name, "required", "is required")
            return False, None
        value = self.body[name]
        if value is None:
            if nullable:
                self.values[name] = None
            else:
                self.add(name, "null_not_allowed", "may not be null")
            return False, None
        return True, value

    # -- field types -----------------------------------------------------------------------------

    def string(self, name: str, *, required: bool = True, nullable: bool = False, max_len: int = 80,
               pattern: str | None = None, upper: bool = False) -> None:
        present, value = self._take(name, required, nullable)
        if not present:
            return
        if not isinstance(value, str):
            return self.add(name, "wrong_type", "must be a string")
        value = value.strip()
        if not value:
            return self.add(name, "blank", "may not be blank")
        if len(value) > max_len:
            return self.add(name, "too_long", f"must be at most {max_len} characters")
        if upper:
            value = value.upper()
        if pattern and not re.fullmatch(pattern, value):
            return self.add(name, "invalid_format", "has the wrong format")
        self.values[name] = value

    def integer(self, name: str, *, required: bool = True, nullable: bool = False,
                minimum: int | None = None, maximum: int | None = None) -> None:
        present, value = self._take(name, required, nullable)
        if not present:
            return
        if not isinstance(value, int) or isinstance(value, bool):
            return self.add(name, "wrong_type", "must be an integer")
        if (minimum is not None and value < minimum) or (maximum is not None and value > maximum):
            return self.add(name, "out_of_range", f"must be from {minimum} to {maximum}")
        self.values[name] = value

    def number(self, name: str, *, required: bool = True, nullable: bool = False,
               minimum: float | None = None, maximum: float | None = None, places: int = 2) -> None:
        present, value = self._take(name, required, nullable)
        if not present:
            return
        if not isinstance(value, (int, float)) or isinstance(value, bool):
            return self.add(name, "wrong_type", "must be a number")
        if (minimum is not None and value < minimum) or (maximum is not None and value > maximum):
            return self.add(name, "out_of_range", f"must be from {minimum} to {maximum}")
        if round(value, places) != value:
            return self.add(name, "invalid_format", f"may have at most {places} decimal places")
        self.values[name] = value

    def boolean(self, name: str, *, required: bool = True, nullable: bool = False) -> None:
        present, value = self._take(name, required, nullable)
        if not present:
            return
        if not isinstance(value, bool):
            return self.add(name, "wrong_type", "must be true or false")
        self.values[name] = value

    def enum(self, name: str, choices: tuple[str, ...], *, required: bool = True,
             nullable: bool = False) -> None:
        present, value = self._take(name, required, nullable)
        if not present:
            return
        if not isinstance(value, str):
            return self.add(name, "wrong_type", "must be a string")
        if value not in choices:
            return self.add(name, "not_in_enum", f"must be one of: {', '.join(choices)}")
        self.values[name] = value

    def date(self, name: str, *, required: bool = True, nullable: bool = False,
             earliest: dt.date | None = None, latest: dt.date | None = None) -> None:
        present, value = self._take(name, required, nullable)
        if not present:
            return
        if not isinstance(value, str):
            return self.add(name, "wrong_type", "must be a date string")
        parsed = parse_date(value)
        if parsed is None:
            return self.add(name, "invalid_format", "must be a date YYYY-MM-DD")
        if (earliest is not None and parsed < earliest) or (latest is not None and parsed > latest):
            return self.add(name, "out_of_range", f"must be from {earliest} to {latest}")
        self.values[name] = parsed

    def money(self, name: str, *, required: bool = True, nullable: bool = False,
              maximum: int = 10_000_000) -> None:
        present, value = self._take(name, required, nullable)
        if not present:
            return
        if not isinstance(value, dict):
            return self.add(name, "wrong_type", "must be an object {amount_minor, currency}")
        inner = Fields(value, prefix=self.pointer(name))
        inner.integer("amount_minor", minimum=0, maximum=maximum)
        inner.enum("currency", CURRENCIES)
        inner.check()
        if inner.problems:
            self.problems.extend(inner.problems)
            return
        self.values[name] = inner.values

    # -- result ----------------------------------------------------------------------------------

    def check(self) -> list[dict]:
        """Add unknown-field problems and return every problem found (does not raise)."""
        for key in self.body:
            if key not in self.known:
                self.add(key, "unknown_field", "is not a known field")
        self.known.update(self.body)
        return self.problems

    def done(self) -> dict:
        if self.check():
            raise ValidationFailed(self.problems)
        return self.values


def parse_date(value: str) -> dt.date | None:
    if not isinstance(value, str) or not DATE_RE.fullmatch(value):
        return None
    try:
        return dt.date.fromisoformat(value)
    except ValueError:
        return None
