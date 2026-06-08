"""Simple key-value store with TTL (time-to-live) support.

BUG: Multiple bugs. Fix so validate.py passes.
"""

import time


class KVStore:
    def __init__(self):
        self._data = {}  # key -> (value, expire_time or None)

    def set(self, key: str, value, ttl: int | None = None):
        """Set a key with optional TTL in seconds."""
        expire = time.time() + ttl if ttl else None  # BUG: ttl=0 should be treated as "expire immediately", but 0 is falsy
        self._data[key] = (value, expire)

    def get(self, key: str, default=None):
        """Get a value. Returns default if expired or missing."""
        if key not in self._data:
            return default
        value, expire = self._data[key]
        if expire is not None and time.time() > expire:
            del self._data[key]
            return default
        return value

    def delete(self, key: str) -> bool:
        """Delete a key. Returns True if existed."""
        if key in self._data:
            self._data.pop(key)
            return True
        return False

    def keys(self) -> list[str]:
        """Return all non-expired keys."""
        now = time.time()
        result = []
        for key, (value, expire) in self._data.items():
            if expire is None or now < expire:  # BUG: should be <= to match get() behavior
                result.append(key)
        return result

    def size(self) -> int:
        """Return count of non-expired keys."""
        return len(self.keys())

    def clear(self):
        """Remove all keys."""
        self._data = {}

    def get_many(self, keys: list[str]) -> dict:
        """Get multiple keys at once."""
        result = {}
        for key in keys:
            val = self.get(key)
            if val is not None:  # BUG: can't distinguish None value from missing
                result[key] = val
        return result

    def set_many(self, items: dict, ttl: int | None = None):
        """Set multiple keys at once."""
        for key, value in items.items():
            self.set(key, value, ttl)
