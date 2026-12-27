"""Station names and ids.

Station names arrive from several loggers and from the API. The station key used
for storage, lookups and grouping is canonical(name); the display name is the
first spelling seen.
"""

from __future__ import annotations

import unicodedata


def canonical(name: str) -> str:
    """Key for a station name: Unicode NFC, inner whitespace collapsed, case folded."""
    return " ".join(unicodedata.normalize("NFC", name).split()).casefold()


class StationRegistry:
    def __init__(self) -> None:
        self._display: dict[str, str] = {}

    def register(self, name: str) -> str:
        key = canonical(name)
        if not key:
            raise ValueError("empty station name")
        self._display.setdefault(key, " ".join(name.split()))
        return key

    def display_name(self, key: str) -> str:
        return self._display.get(key, key)

    def keys(self) -> list[str]:
        return sorted(self._display)

    def __contains__(self, name: str) -> bool:
        return canonical(name) in self._display
