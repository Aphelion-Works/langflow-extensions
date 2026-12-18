"""Process-local cache for immutable skill bytes and revision pins.

Keys include the repository, commit, path, and authentication fingerprint.
A public caller cannot read a private caller's entry. Tokens and request
headers are not stored. An expired entry is returned only when the caller
explicitly allows stale results, and it always keeps the original commit.
"""

from __future__ import annotations

import threading
import time
from collections import OrderedDict
from dataclasses import dataclass

_MAX_ENTRIES = 256
_MAX_BYTES = 32 * 1024 * 1024


@dataclass
class CacheHit:
    payload: bytes | str
    age_seconds: int
    etag: str | None
    stale: bool


@dataclass
class _Entry:
    payload: bytes | str
    stored_at: float
    etag: str | None
    size: int


class ContentCache:
    """Bounded LRU cache. ``pins`` store a resolved commit for a moving ref."""

    def __init__(
        self, *, max_entries: int = _MAX_ENTRIES, max_bytes: int = _MAX_BYTES
    ) -> None:
        self._lock = threading.Lock()
        self._entries: OrderedDict[tuple, _Entry] = OrderedDict()
        self._pins: OrderedDict[tuple, _Entry] = OrderedDict()
        self._max_entries = max_entries
        self._max_bytes = max_bytes
        self._bytes = 0

    def get(
        self, key: tuple, *, ttl_seconds: int, allow_expired: bool
    ) -> CacheHit | None:
        with self._lock:
            entry = self._entries.get(key)
            if entry is None:
                return None
            age = int(max(0, time.monotonic() - entry.stored_at))
            expired = age > ttl_seconds
            if expired and not allow_expired:
                return None
            self._entries.move_to_end(key)
            return CacheHit(
                payload=entry.payload, age_seconds=age, etag=entry.etag, stale=expired
            )

    def get_pin(
        self, key: tuple, *, ttl_seconds: int, allow_expired: bool
    ) -> CacheHit | None:
        with self._lock:
            entry = self._pins.get(key)
            if entry is None:
                return None
            age = int(max(0, time.monotonic() - entry.stored_at))
            expired = age > ttl_seconds
            if expired and not allow_expired:
                return None
            self._pins.move_to_end(key)
            return CacheHit(
                payload=entry.payload, age_seconds=age, etag=entry.etag, stale=expired
            )

    def put(self, key: tuple, payload: bytes, *, etag: str | None) -> None:
        self._put(self._entries, key, payload, etag=etag, size=len(payload))

    def put_pin(self, key: tuple, commit: str) -> None:
        self._put(self._pins, key, commit, etag=None, size=len(commit))

    def touch(self, key: tuple, *, etag: str | None) -> None:
        with self._lock:
            entry = self._entries.get(key)
            if entry is None:
                return
            entry.stored_at = time.monotonic()
            if etag:
                entry.etag = etag
            self._entries.move_to_end(key)

    def clear(self, auth_fingerprint: str | None = None) -> int:
        with self._lock:
            removed = self._drop(self._entries, auth_fingerprint) + self._drop(
                self._pins, auth_fingerprint
            )
            return removed

    def _put(
        self,
        store: OrderedDict[tuple, _Entry],
        key: tuple,
        payload: bytes | str,
        *,
        etag: str | None,
        size: int,
    ) -> None:
        with self._lock:
            previous = store.pop(key, None)
            if previous is not None and store is self._entries:
                self._bytes -= previous.size
            store[key] = _Entry(
                payload=payload, stored_at=time.monotonic(), etag=etag, size=size
            )
            if store is self._entries:
                self._bytes += size
            self._evict()

    def _evict(self) -> None:
        while len(self._entries) > self._max_entries or self._bytes > self._max_bytes:
            _, entry = self._entries.popitem(last=False)
            self._bytes -= entry.size
        while len(self._pins) > self._max_entries:
            self._pins.popitem(last=False)

    def _drop(
        self, store: OrderedDict[tuple, _Entry], auth_fingerprint: str | None
    ) -> int:
        if auth_fingerprint is None:
            count = len(store)
            if store is self._entries:
                self._bytes = 0
            store.clear()
            return count
        keys = [key for key in store if auth_fingerprint in key]
        for key in keys:
            entry = store.pop(key)
            if store is self._entries:
                self._bytes -= entry.size
        return len(keys)


GLOBAL_CACHE = ContentCache()


def clear_cache(auth_fingerprint: str | None = None) -> int:
    return GLOBAL_CACHE.clear(auth_fingerprint)
