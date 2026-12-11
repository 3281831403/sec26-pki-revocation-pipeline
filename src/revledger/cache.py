"""Bounded store for assembled result lists.

The store is keyed by the full condition tuple (issuer, floor, since, limit),
so two conditions that share an issuer and limit but differ in floor or since
never alias.  Eviction is deterministic LRU via :class:`collections.OrderedDict`;
a capacity of zero disables residency entirely.  The cache only holds canonical
hit lists -- callers always receive copies -- so mutating a returned list can
never corrupt later answers.
"""

from __future__ import annotations

from collections import OrderedDict


class Cache:
    """A small key/value store with a bounded resident count."""

    __slots__ = ("capacity", "_data", "hits", "misses")

    def __init__(self, capacity=8):
        self.capacity = max(0, int(capacity))
        self._data = OrderedDict()
        self.hits = 0
        self.misses = 0

    def get(self, key):
        if key in self._data:
            self.hits += 1
            self._data.move_to_end(key)
            return self._data[key]
        self.misses += 1
        return None

    def put(self, key, value):
        if self.capacity <= 0:
            return
        if key in self._data:
            self._data.move_to_end(key)
            self._data[key] = value
            return
        if len(self._data) >= self.capacity:
            self._data.popitem(last=False)
        self._data[key] = value

    def stats(self):
        return {
            "hits": self.hits,
            "misses": self.misses,
            "size": len(self._data),
        }

    def keys(self):
        return sorted(repr(key) for key in self._data)
