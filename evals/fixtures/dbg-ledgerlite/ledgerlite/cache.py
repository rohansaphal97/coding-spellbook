"""A small memo cache for pure lookups (catalog prices, tax rates)."""

from __future__ import annotations

from collections import OrderedDict
from typing import Callable


class LookupCache:
    """Memoize `fn`. The cache key is the tuple of the first `key_len` positional arguments,
    so arguments after those must not change the result. Least recently used keys are dropped
    when the cache is full."""

    def __init__(self, fn: Callable, key_len: int, max_size: int = 4096):
        if key_len <= 0:
            raise ValueError("key_len must be positive")
        self._fn = fn
        self.key_len = key_len
        self.max_size = max_size
        self._data: "OrderedDict[tuple, object]" = OrderedDict()
        self.hits = 0
        self.misses = 0

    def __call__(self, *args):
        key = args[: self.key_len]
        if key in self._data:
            self.hits += 1
            self._data.move_to_end(key)
            return self._data[key]
        self.misses += 1
        value = self._fn(*args)
        self._data[key] = value
        if len(self._data) > self.max_size:
            self._data.popitem(last=False)
        return value

    def invalidate(self, first) -> int:
        """Drop every cached key whose first element is `first`. Returns the number dropped."""
        stale = [key for key in self._data if key[0] == first]
        for key in stale:
            del self._data[key]
        return len(stale)

    def clear(self) -> None:
        self._data.clear()

    def __len__(self) -> int:
        return len(self._data)
