"""Money as integer cents. All rounding goes through Money.scale (half-up on cents)."""

from __future__ import annotations

from dataclasses import dataclass
from decimal import ROUND_HALF_UP, Decimal, InvalidOperation

from . import settings

_ONE = Decimal("1")


class CurrencyMismatch(ValueError):
    pass


def _to_decimal(value) -> Decimal:
    if isinstance(value, Decimal):
        return value
    if isinstance(value, float):
        # Floats are converted through their shortest repr, so 0.1 means 0.1.
        return Decimal(repr(value))
    return Decimal(str(value))


@dataclass(frozen=True, order=False)
class Money:
    cents: int
    currency: str = settings.DEFAULT_CURRENCY

    @classmethod
    def parse(cls, text: str, currency: str = settings.DEFAULT_CURRENCY) -> "Money":
        cleaned = text.strip().replace(",", "").lstrip("$")
        try:
            amount = Decimal(cleaned)
        except InvalidOperation as exc:
            raise ValueError(f"not a money amount: {text!r}") from exc
        return cls(int((amount * 100).quantize(_ONE, rounding=ROUND_HALF_UP)), currency)

    @classmethod
    def zero(cls, currency: str = settings.DEFAULT_CURRENCY) -> "Money":
        return cls(0, currency)

    def _check(self, other: "Money") -> None:
        if not isinstance(other, Money):
            raise TypeError(f"expected Money, got {type(other).__name__}")
        if other.currency != self.currency:
            raise CurrencyMismatch(f"{self.currency} vs {other.currency}")

    def __add__(self, other: "Money") -> "Money":
        self._check(other)
        return Money(self.cents + other.cents, self.currency)

    def __sub__(self, other: "Money") -> "Money":
        self._check(other)
        return Money(self.cents - other.cents, self.currency)

    def __neg__(self) -> "Money":
        return Money(-self.cents, self.currency)

    def __lt__(self, other: "Money") -> bool:
        self._check(other)
        return self.cents < other.cents

    def __le__(self, other: "Money") -> bool:
        self._check(other)
        return self.cents <= other.cents

    def times(self, qty: int) -> "Money":
        return Money(self.cents * int(qty), self.currency)

    def scale(self, factor) -> "Money":
        """Multiply by a factor (rate, percentage fraction, ratio) and round half-up to whole cents."""
        exact = Decimal(self.cents) * _to_decimal(factor)
        return Money(int(exact.quantize(_ONE, rounding=ROUND_HALF_UP)), self.currency)

    def allocate(self, parts: int) -> list["Money"]:
        """Split into `parts` amounts that add up exactly; earlier parts get the extra cents."""
        if parts <= 0:
            raise ValueError("parts must be positive")
        base, extra = divmod(self.cents, parts)
        return [Money(base + (1 if i < extra else 0), self.currency) for i in range(parts)]

    def is_zero(self) -> bool:
        return self.cents == 0

    def format(self) -> str:
        sign = "-" if self.cents < 0 else ""
        whole, frac = divmod(abs(self.cents), 100)
        return f"{sign}{whole:,}.{frac:02d} {self.currency}"

    def __str__(self) -> str:
        return self.format()


def total(amounts, currency: str = settings.DEFAULT_CURRENCY) -> Money:
    result = Money.zero(currency)
    for amount in amounts:
        result = result + amount
    return result
